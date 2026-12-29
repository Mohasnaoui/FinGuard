package fg;

import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;

class RiskTest {
  // A transfer stopped by a hard rule never needs a profile lookup or external call.
  private final Risk risk = new Risk(new JdbcTemplate(), new ObjectMapper(), "http://localhost:1");

  private Risk.Decision transfer(boolean authenticated, long amount, long balance) {
    var p =
        new Bank.Payment(
            UUID.randomUUID(), 1, 2, null, amount, Bank.Channel.TRANSFER, authenticated, false);
    var decision = risk.evaluate(p, balance);
    assertEquals("DECLINED", decision.status());
    assertNull(decision.score());
    return decision;
  }

  @Test
  void authenticationIsMandatory() {
    assertEquals("Authentification échouée", transfer(false, 100, 200).reasons());
  }

  @Test
  void insufficientBalance() {
    assertEquals("Solde insuffisant", transfer(true, 101, 100).reasons());
  }

  @Test
  void demoLimit() {
    assertEquals("Plafond de démonstration dépassé", transfer(true, 10000001, 20000000).reasons());
  }
}
