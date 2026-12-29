import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ShieldCheck,
  Activity,
  ArrowLeftRight,
  ScanEye,
  Plus,
  Search,
  X,
  ChevronRight,
  Wallet,
  Lock,
  Check,
  TriangleAlert,
  Download,
} from "lucide-react";
import "./style.css";

const labels = {
  APPROVED: "Autorisée",
  REVIEW: "À vérifier",
  DECLINED: "Refusée",
};
type Status = keyof typeof labels;
type Op = {
  id: string;
  source: number;
  merchant: number;
  target: number;
  created: string;
  status: Status;
  score: number | null;
  amount: number;
  channel: string;
  inputs: string;
  model: string;
  reasons: string;
  note: string;
  authenticated: boolean;
};
type Account = { id: number; name: string; city: string; balance: number };
type Data = {
  items: Op[];
  open: Op[];
  accounts: Account[];
  merchants: Account[];
  metrics: { total: number; pending: number; frauds: number; volume: number };
};
const money = (n: number) =>
  (n / 100).toLocaleString("fr-FR", { minimumFractionDigits: n % 100 ? 2 : 0 });
const date = (v: string) =>
  new Date(v).toLocaleString("fr-FR", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
const badge = (o: Op) => (
  <span className={"pill " + o.status}>{labels[o.status]}</span>
);
async function api(path: string, body?: object) {
  const res = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (!res.ok)
    throw Error(
      (await res.json().catch(() => ({}))).message || "Service indisponible",
    );
  return res.json();
}
function App() {
  const [data, set] = useState<Data>(),
    [offline, off] = useState(false),
    [tab, page] = useState(0),
    [filter, choose] = useState(""),
    [query, search] = useState("");
  const [selected, show] = useState<Op>(),
    [form, create] = useState(false),
    [channel, change] = useState("WEB"),
    [note, write] = useState(""),
    [busy, wait] = useState(false),
    [error, warn] = useState("");
  const [key, renew] = useState(""),
    [source, from] = useState(1);
  async function refresh() {
    try {
      set(await api("state"));
      off(false);
    } catch {
      off(true);
    }
  }
  function close() {
    show(undefined);
    create(false);
    warn("");
    write("");
  }
  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 4000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy) close();
    };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [busy]);
  if (!data)
    return (
      <main>
        {offline
          ? "Connexion au serveur en attente…"
          : "Chargement de FinGuard…"}
      </main>
    );
  const { accounts, merchants, metrics: m, items, open } = data;
  const name = (id: number, list = accounts) =>
    list.find((a) => a.id === id)?.name || "—";
  const dest = (o: Op) =>
    o.target ? name(o.target) : name(o.merchant, merchants);
  const rows = (tab === 1 ? open : items).filter(
    (o) =>
      (tab === 1 || !filter || filter === o.status) &&
      [dest(o), name(o.source), o.id, o.channel]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  const o = selected,
    f = o && JSON.parse(o.inputs),
    transfer = channel === "TRANSFER";
  const counts = Object.keys(labels).map(
    (s) => items.filter((a) => a.status === s).length,
  );
  async function send(path: string, body: object) {
    wait(true);
    warn("");
    try {
      const result = await api(path, body);
      create(false);
      show(result);
      await refresh();
    } catch (e) {
      warn((e as Error).message);
    } finally {
      wait(false);
    }
  }
  function csv() {
    const lines = rows.map((o) =>
      [
        o.id,
        o.created,
        o.channel,
        o.source,
        dest(o),
        o.amount,
        o.score,
        o.status,
      ].join(";"),
    );
    const url = URL.createObjectURL(
      new Blob([
        [
          "ID;ISO;Canal;Source;Destination;Centimes;Score;Statut",
          ...lines,
        ].join("\n"),
      ]),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = "operations.csv";
    a.click();
    URL.revokeObjectURL(url);
  }
  return (
    <>
      <header>
        <nav>
          <b className="brand">
            <ShieldCheck />
            FinGuard
          </b>
          {["Supervision", "Investigations", "Comptes"].map((t, i) => (
            <button
              key={t}
              className={tab === i ? "active" : ""}
              onClick={() => {
                page(i);
                choose("");
                search("");
              }}
            >
              {t}
              {i === 1 && <em>{m.pending}</em>}
            </button>
          ))}
          <small className="env">● &nbsp; Simulation locale</small>
        </nav>
      </header>
      <main>
        <div className="line">
          <div>
            <small className="kicker">RISQUE & PAIEMENTS</small>
            <h1>
              {
                [
                  "Vue d’ensemble",
                  "Dossiers à vérifier",
                  "Comptes de démonstration",
                ][tab]
              }
            </h1>
          </div>
          <button
            className="primary"
            onClick={() => {
              renew(crypto.randomUUID());
              create(true);
            }}
          >
            <Plus /> Simuler une opération
          </button>
        </div>
        {offline && (
          <p className="alert">
            Connexion interrompue · dernière vue conservée
          </p>
        )}
        {tab === 0 && (
          <>
            <section className="cards">
              {[
                [ArrowLeftRight, "Opérations", m.total],
                [Wallet, "Volume autorisé", money(m.volume) + " DH"],
                [ScanEye, "À vérifier", m.pending],
                [ShieldCheck, "Fraudes confirmées", m.frauds],
              ].map(([Icon, title, value]: any, i) => (
                <article key={i}>
                  <div>
                    <small>{title}</small>
                    <strong>{value}</strong>
                  </div>
                  <Icon />
                </article>
              ))}
            </section>
            <section className="overview">
              <article>
                <div className="line">
                  <h3>Score de risque</h3>
                  <small>Du plus ancien au plus récent</small>
                </div>
                <div className="chart">
                  {items
                    .slice(0, 30)
                    .reverse()
                    .map((a) => (
                      <button
                        title={dest(a) + " · " + (a.score ?? "Non calculé")}
                        key={a.id}
                        onClick={() => show(a)}
                      >
                        <span
                          className={a.status}
                          style={{ height: Math.max(a.score ?? 0, 3) + "%" }}
                        >
                          <b>{a.score ?? "—"}</b>
                        </span>
                      </button>
                    ))}
                </div>
                <small>
                  Seuil du modèle à 60 / 100 · Les règles peuvent aussi
                  déclencher une vérification.
                </small>
              </article>
              <article>
                <h3>Décisions récentes</h3>
                <div className="strip">
                  {counts.map((n, i) => (
                    <div key={i} style={{ flex: n }} />
                  ))}
                </div>
                {Object.values(labels).map((t, i) => (
                  <div className="stat" key={t}>
                    <i />
                    {t}
                    <b>{counts[i]}</b>
                  </div>
                ))}
              </article>
            </section>
          </>
        )}
        {tab === 2 ? (
          <section className="accounts">
            {accounts.map((a) => (
              <article key={a.id}>
                <h3>{a.name}</h3>
                <small>
                  Compte 00{a.id} · {a.city}
                </small>
                <strong>{money(a.balance)} DH</strong>
              </article>
            ))}
          </section>
        ) : (
          <article className="table">
            <div className="tools">
              <h3>{tab ? "File d’investigation" : "Opérations récentes"}</h3>
              <label className="find">
                <Search />
                <input
                  placeholder="Client, commerce, ID…"
                  value={query}
                  onChange={(e) => search(e.target.value)}
                />
              </label>
              {!tab && (
                <select
                  aria-label="Statut"
                  value={filter}
                  onChange={(e) => choose(e.target.value)}
                >
                  <option value="">Tous les statuts</option>
                  {Object.entries(labels).map(([k, t]) => (
                    <option key={k} value={k}>
                      {t}
                    </option>
                  ))}
                </select>
              )}
              <button onClick={csv} title="Exporter le CSV">
                <Download />
                CSV
              </button>
            </div>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    {[
                      "Date",
                      "Client",
                      "Destination",
                      "Canal",
                      "Montant",
                      "Score",
                      "Décision",
                      "",
                    ].map((t) => (
                      <th key={t}>{t}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((a) => (
                    <tr key={a.id} onClick={() => show(a)}>
                      <td>{date(a.created)}</td>
                      <td>
                        <b>{name(a.source)}</b>
                      </td>
                      <td>{dest(a)}</td>
                      <td>{a.channel}</td>
                      <td>
                        <b>{money(a.amount)} DH</b>
                      </td>
                      <td>{a.score ?? "—"}</td>
                      <td>{badge(a)}</td>
                      <td>
                        <button aria-label="Détail">
                          <ChevronRight />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <footer>
              {rows.length
                ? rows.length + " opération(s) affichée(s)"
                : "Aucune opération à afficher"}
              {!tab && " · Historique des 500 dernières opérations"}
            </footer>
          </article>
        )}
      </main>
      {(form || o) && (
        <div
          className="overlay"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget && !busy) close();
          }}
        >
          <aside role="dialog" aria-modal="true">
            <div className="line">
              <h2>{form ? "Simulation" : "Détail de l’opération"}</h2>
              <button aria-label="Fermer" disabled={busy} onClick={close}>
                <X />
              </button>
            </div>
            {form && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const v = new FormData(e.currentTarget);
                  send("operations", {
                    id: key,
                    source,
                    channel,
                    [transfer ? "target" : "merchant"]: Number(v.get("dest")),
                    amount: Math.round(Number(v.get("mad")) * 100),
                    authenticated: v.has("auth"),
                    newDevice: v.has("device"),
                  });
                }}
              >
                <label>
                  Compte à débiter
                  <select
                    value={source}
                    onChange={(e) => from(+e.target.value)}
                  >
                    {accounts.map((a) => (
                      <option value={a.id} key={a.id}>
                        {a.name} · {money(a.balance)} DH
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Canal
                  <select
                    value={channel}
                    onChange={(e) => change(e.target.value)}
                  >
                    {["WEB", "POS", "ATM", "TRANSFER"].map((v, i) => (
                      <option key={v} value={v}>
                        {
                          [
                            "Achat en ligne",
                            "Terminal de paiement",
                            "Retrait GAB",
                            "Virement",
                          ][i]
                        }
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Destination
                  <select
                    key={channel + source}
                    name="dest"
                    defaultValue={
                      transfer ? undefined : channel === "ATM" ? 5 : 3
                    }
                  >
                    {(transfer
                      ? accounts.filter((a) => a.id !== source)
                      : merchants.filter(
                          (a) => (channel === "ATM") === (a.id === 5),
                        )
                    ).map((a) => (
                      <option value={a.id} key={a.id}>
                        {a.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Montant en DH
                  <input
                    type="number"
                    name="mad"
                    required
                    min=".01"
                    step=".01"
                    max="500000"
                    defaultValue="20000"
                  />
                </label>
                <label>
                  <input type="checkbox" name="auth" defaultChecked />{" "}
                  Authentification réussie
                </label>
                {["WEB", "TRANSFER"].includes(channel) && (
                  <label>
                    <input type="checkbox" name="device" /> Nouvel appareil
                  </label>
                )}
                <button className="primary" disabled={busy}>
                  Analyser l’opération
                </button>
              </form>
            )}
            {o && (
              <>
                <strong>{money(o.amount)} DH</strong>
                {badge(o)}
                <p>{o.reasons}</p>
                {Object.entries({
                  Client: name(o.source),
                  Destination: dest(o),
                  Canal: o.channel,
                  Date: date(o.created),
                  Authentification: o.authenticated ? "Réussie" : "Échouée",
                  "Score du modèle":
                    o.score == null ? "Non calculé" : o.score + " / 100",
                  Version: o.model,
                  "Montant / habitude": f.ratio?.toFixed(2),
                  "Opérations en 1 min": f.velocity,
                  Signalements: f.cases,
                  "Nouvel appareil":
                    f.device == null ? undefined : f.device ? "Oui" : "Non",
                }).map(
                  ([k, v]) =>
                    v != null && (
                      <div className="stat" key={k}>
                        {k}
                        <b>{String(v)}</b>
                      </div>
                    ),
                )}
                {f.contributions && (
                  <details>
                    <summary>Explication du modèle · SHAP</summary>
                    <p>
                      Chaque valeur indique comment le facteur modifie le score
                      brut du modèle, en log-odds. Un signe positif augmente le
                      risque estimé.
                    </p>
                    {Object.entries({
                      cases: "Signalements",
                      ratio: "Montant relatif",
                      device: "Appareil",
                      velocity: "Fréquence",
                    }).map(([k, title]) => (
                      <div key={k} className="stat">
                        {title}
                        <b>
                          {f.contributions[k] > 0 ? "+" : ""}
                          {f.contributions[k].toFixed(2)}
                        </b>
                      </div>
                    ))}
                  </details>
                )}
                <p>
                  <small>{o.id}</small>
                </p>
                {o.note && <p>Conclusion · {o.note}</p>}
                {o.status === "REVIEW" && (
                  <>
                    <label>
                      Justification de la décision
                      <textarea
                        value={note}
                        maxLength={240}
                        onChange={(e) => write(e.target.value)}
                        placeholder="Résultat de la vérification…"
                      />
                    </label>
                    {[false, true].map((fraud) => (
                      <button
                        className={fraud ? "danger" : "primary"}
                        disabled={!note.trim() || busy}
                        key={String(fraud)}
                        onClick={() =>
                          send("operations/" + o.id + "/review", {
                            fraud,
                            note,
                          })
                        }
                      >
                        {fraud ? (
                          <>
                            <Lock /> Confirmer la fraude et refuser
                          </>
                        ) : (
                          <>
                            <Check /> Autoriser et débiter
                          </>
                        )}
                      </button>
                    ))}
                  </>
                )}
              </>
            )}
            {error && (
              <p className="alert">
                <TriangleAlert /> {error}
              </p>
            )}
          </aside>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
