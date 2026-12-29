package fg;

import static org.springframework.http.HttpStatus.*;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.*;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@SpringBootApplication
@RestController
@RequestMapping("/api")
public class Bank {
  public static void main(String[] args) {
    SpringApplication.run(Bank.class, args);
  }

  private static final String READ_OPS =
      """
      select id, source, target, merchant, amount, channel, authenticated, new_device,
             created, status, score, reasons, model, label, note, resolved, features::text as inputs
      from operations
      """;
  private final JdbcTemplate db;
  private final Risk risk;

  public Bank(JdbcTemplate db, Risk risk) {
    this.db = db;
    this.risk = risk;
  }

  enum Channel {
    WEB,
    POS,
    ATM,
    TRANSFER
  }

  record Payment(
      @NotNull UUID id,
      @Positive int source,
      Integer target,
      Integer merchant,
      @Min(1) @Max(50000000) long amount,
      @NotNull Channel channel,
      @NotNull Boolean authenticated,
      @NotNull Boolean newDevice) {}

  record Verdict(@NotNull Boolean fraud, @NotBlank @Size(max = 240) String note) {}

  @GetMapping("/state")
  @Transactional(
      readOnly = true,
      isolation = org.springframework.transaction.annotation.Isolation.REPEATABLE_READ)
  public Map<String, Object> state() {
    return Map.of(
        "accounts",
        db.queryForList("select * from accounts order by id"),
        "merchants",
        db.queryForList("select * from merchants order by id"),
        "items",
        db.queryForList(READ_OPS + " order by created desc limit 500"),
        "open",
        db.queryForList(READ_OPS + " where status='REVIEW' order by created"),
        "metrics",
        db.queryForMap(
            """
            select count(*) as total,count(*) filter(where status='REVIEW') as pending,
            count(*) filter(where label) as frauds,
            coalesce(sum(amount) filter(where status='APPROVED'),0) as volume
            from operations\
            """));
  }

  @GetMapping("/operations/{id}")
  public Map<String, Object> get(@PathVariable UUID id) {
    return db.queryForList(READ_OPS + " where id=?", id).stream()
        .findFirst()
        .orElseThrow(() -> new ResponseStatusException(NOT_FOUND));
  }

  // Acquire account locks in the same order for both directions of a transfer.
  private long lock(int source, Integer target) {
    var rows =
        db.queryForList(
            "select * from accounts where id in (?,?) order by id for update", source, target);
    if (rows.size() != (target == null ? 1 : 2))
      throw new ResponseStatusException(BAD_REQUEST, "Compte invalide");
    return rows.stream()
        .filter(a -> a.get("id").equals(source))
        .mapToLong(a -> (Long) a.get("balance"))
        .findFirst()
        .orElseThrow();
  }

  @PostMapping("/operations")
  @Transactional
  public Map<String, Object> create(@Valid @RequestBody Payment p) {
    boolean transfer = p.channel() == Channel.TRANSFER;
    if (transfer != (p.target() != null)
        || transfer == (p.merchant() != null)
        || Objects.equals(p.target(), p.source()))
      throw new ResponseStatusException(BAD_REQUEST, "Destination incompatible");
    db.queryForList("select pg_advisory_xact_lock(?)", (long) p.id().hashCode());
    var prior = db.queryForList("select * from operations where id=?", p.id());
    if (!prior.isEmpty()) {
      var a = prior.get(0);
      if (!new Payment(
              p.id(),
              (int) a.get("source"),
              (Integer) a.get("target"),
              (Integer) a.get("merchant"),
              (long) a.get("amount"),
              Channel.valueOf((String) a.get("channel")),
              (Boolean) a.get("authenticated"),
              (Boolean) a.get("new_device"))
          .equals(p)) throw new ResponseStatusException(CONFLICT, "Identifiant déjà utilisé");
      return get(p.id());
    }
    long balance = lock(p.source(), p.target());
    var decision = risk.evaluate(p, balance);
    db.update(
        """
        insert into operations(id,source,target,merchant,amount,channel,authenticated,new_device,
        status,score,reasons,features,model) values(?,?,?,?,?,?,?,?,?,?,?,?::jsonb,?)\
        """,
        p.id(),
        p.source(),
        p.target(),
        p.merchant(),
        p.amount(),
        p.channel().name(),
        p.authenticated(),
        p.newDevice(),
        decision.status(),
        decision.score(),
        decision.reasons(),
        decision.inputs(),
        decision.model());
    if (decision.status().equals("APPROVED")) settle(p.id(), p.source(), p.target(), p.amount());
    return get(p.id());
  }

  private void settle(UUID id, int source, Integer target, long amount) {
    entry(id, source, -amount);
    if (target != null) entry(id, target, amount);
  }

  private void entry(UUID id, int account, long delta) {
    db.update("insert into ledger values(?,?,?)", id, account, delta);
    db.update("update accounts set balance=balance+? where id=?", delta, account);
  }

  @PostMapping("/operations/{id}/review")
  @Transactional
  public Map<String, Object> review(@PathVariable UUID id, @Valid @RequestBody Verdict v) {
    if (db.queryForList("select id from operations where id=? for update", id).isEmpty())
      throw new ResponseStatusException(NOT_FOUND);
    var row = get(id);
    if (!row.get("status").equals("REVIEW"))
      throw new ResponseStatusException(CONFLICT, "Dossier déjà traité ou non éligible");
    int source = (int) row.get("source");
    Integer target = (Integer) row.get("target");
    long amount = (Long) row.get("amount");
    if (!v.fraud()) {
      if (lock(source, target) < amount)
        throw new ResponseStatusException(CONFLICT, "Solde devenu insuffisant");
      settle(id, source, target, amount);
    }
    db.update(
        "update operations set status=?,label=?,note=?,resolved=clock_timestamp() where id=?",
        v.fraud() ? "DECLINED" : "APPROVED",
        v.fraud(),
        v.note(),
        id);
    return get(id);
  }
}
