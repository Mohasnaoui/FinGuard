package fg;

import static org.springframework.http.HttpStatus.BAD_REQUEST;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.client.*;
import org.springframework.web.server.ResponseStatusException;

@Service
class Risk {
  record Decision(String status, Integer score, String reasons, String inputs, String model) {}

  record Prediction(Double risk, String version, Map<String, Double> contributions, Double base) {}

  private final JdbcTemplate db;
  private final RestClient client;
  private final ObjectMapper mapper;

  Risk(JdbcTemplate db, ObjectMapper mapper, @Value("${scoring.url}") String url) {
    this.db = db;
    this.mapper = mapper;
    var http = new SimpleClientHttpRequestFactory();
    http.setConnectTimeout(500);
    http.setReadTimeout(900);
    client = RestClient.builder().baseUrl(url).requestFactory(http).build();
  }

  Decision evaluate(Bank.Payment p, long balance) {
    int cases = 0;
    if (p.merchant() != null) {
      var found =
          db.queryForList(
              """
              select prior_cases + (select count(distinct source) from operations
               where merchant=m.id and label=true) from merchants m where id=?\
              """,
              Integer.class,
              p.merchant());
      if (found.isEmpty()) throw new ResponseStatusException(BAD_REQUEST, "Commerçant inconnu");
      cases = found.get(0);
    }
    if (!p.authenticated()) return declined("Authentification échouée");
    if (balance < p.amount()) return declined("Solde insuffisant");
    if (p.amount() > 10000000) return declined("Plafond de démonstration dépassé");
    double typical =
        db.queryForObject(
            """
            select coalesce((select percentile_cont(0.5) within group(order by amount)
              from operations where source=a.id and status='APPROVED'
              and created>now()-interval '30 days' having count(*)>=10),typical)
            from accounts a where id=?\
            """,
            Double.class,
            p.source());
    int velocity =
        db.queryForObject(
            """
            select count(*) from operations where source=? and created>now()-interval '1 minute'
            """,
            Integer.class,
            p.source());
    double ratio = p.amount() / typical;
    var features =
        Map.of(
            "ratio", ratio, "velocity", velocity, "cases", cases, "device", p.newDevice() ? 1 : 0);
    String snapshot = mapper.valueToTree(features).toString();
    List<String> flags = new ArrayList<>();
    if (ratio >= 8) flags.add("Montant inhabituel");
    if (cases >= 2) flags.add("Signalements liés au commerçant");
    if (velocity >= 5) flags.add("Opérations rapprochées");
    if (p.newDevice()) flags.add("Nouvel appareil");
    boolean review = cases >= 2 || velocity >= 5 || (ratio >= 8 && p.newDevice());
    try {
      Prediction result =
          client.post().uri("/predict").body(features).retrieve().body(Prediction.class);
      if (result == null
          || result.risk() == null
          || result.version() == null
          || !(result.risk() >= 0 && result.risk() <= 1)) throw new IllegalStateException();
      if (result.contributions() != null) {
        com.fasterxml.jackson.databind.node.ObjectNode details = mapper.valueToTree(features);
        details.set("contributions", mapper.valueToTree(result.contributions()));
        details.put("base", result.base());
        snapshot = details.toString();
      }
      int score = (int) Math.round(result.risk() * 100);
      if (score >= 60) {
        flags.add("Score du modèle élevé");
        review = true;
      }
      if (flags.isEmpty()) flags.add("Profil habituel");
      return new Decision(
          review ? "REVIEW" : "APPROVED",
          score,
          String.join(" · ", flags),
          snapshot,
          result.version());
    } catch (RestClientException | IllegalStateException e) {
      return new Decision("REVIEW", null, "Modèle indisponible", snapshot, "offline");
    }
  }

  private Decision declined(String reason) {
    return new Decision("DECLINED", null, reason, "{}", "rules");
  }
}
