import { useState as state, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  Plus,
  RotateCcw,
  ChevronDown,
  Check,
  Truck,
  PackageCheck,
  MessageSquareText,
  ClipboardList,
  Database,
  LockKeyhole,
  Clock3,
  Users,
  RefreshCw,
  X,
  Shirt,
} from "lucide-react";
import { Desk } from "./Desk";
import { Comparison } from "./Comparison";
import { AdviceSheet, Chain } from "./Planning";
import { Jacket } from "./Jacket";
import "@fontsource-variable/inter";
import "./style.css";

const names = {
  three: "Three jackets",
  delhi: "Delhi winter drive",
  two: "Two volunteers",
  rescue: "Reroute",
  fresh: "Fresh drive",
};
type Name = keyof typeof names;
type Obj = Record<string, any>;
type J = {
  holder?: string;
  lease?: string;
  size: string;
  point: string;
  status: string;
  slot: string;
};
type R = {
  preferred: string;
  point: string;
  priority: string;
  fit: Record<string, number>;
};
type Drive = {
  updated_at: number;
  version: number;
  transactions: number;
  j: Record<string, J>;
  r: Record<string, R>;
  last: Obj;
  estimated_bytes: number;
  inventory: { total: number; hub: number; carried: number; delivered: number };
  shortages: Record<string, string>;
  returned?: boolean;
  cancelled?: { slot: string; point: string };
};
type Job = { intent: Obj; key: string; who: number };
const sizes = ["XS", "S", "M", "L", "XL", "XXL"];
const entries = Object.entries;
const next = (items: Obj, prefix: string) => {
  let i = 1;
  while (items[prefix + String(i).padStart(3, "0")]) i++;
  return prefix + String(i).padStart(3, "0");
};
const assigned = (d: Drive) =>
  Object.fromEntries(
    entries(d.j)
      .filter(([, j]) => j.slot)
      .map(([k, j]) => [j.slot, k]),
  );
const critical = (d: Drive) =>
  Object.keys(assigned(d)).filter((s) => d.r[s].priority === "Critical").length;
const count = (d: Drive) => Object.keys(assigned(d)).length;
const job = (intent: Obj, who = 0): Job => ({
  intent,
  who,
  key: crypto.randomUUID(),
});
let tokens: string[] = [];
const drives: Record<string, string[]> = {};
let policy = "Domain";
let local = true,
  points: string[] = [];
async function api(
  path: string,
  body?: Obj,
  who = 0,
  key?: string,
): Promise<any> {
  const drive = path.split("/")[0];
  const auth = local ? (drives[drive] ??= []) : tokens;
  if (!auth[who] && local) {
    const r = await fetch("/api/session?drive=" + drive + "&volunteer=" + who, {
      method: "POST",
    });
    if (!r.ok) throw Error("Session unavailable.");
    auth[who] = (await r.json()).token;
  }
  const r = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + (auth[who] || ""),
      ...(key
        ? { "Idempotency-Key": key, "X-CoatBank-Confirm": body?.op }
        : {}),
    },
    body: JSON.stringify(body),
  });
  const out = await r.json().catch(() => ({}));
  if (r.status === 401) auth[who] = "";
  if (!r.ok)
    throw Object.assign(
      Error(out.detail?.message || out.detail || "Connection lost."),
      { status: r.status, alt: out.detail?.alternative },
    );
  return out;
}
function App() {
  const [name, setName] = state<Name>("three"),
    [ready, setReady] = state(false),
    [error, setError] = state("");
  useEffect(() => {
    fetch("/api/config")
      .then((r) => r.json())
      .then((c) => {
        local = c.local;
        policy = c.policy;
        points = c.points;
        setReady(true);
      })
      .catch(() => setError("Could not connect to CoatBank."));
  }, []);
  return (
    <>
      <header>
        <div className="wrap bar">
          <div className="logo">
            <svg viewBox="0 0 40 40" width="38" aria-hidden="true">
              <rect width="40" height="40" rx="11" fill="#ff7548" />
              <path
                d="M16 13a4 4 0 1 1 5 4l-1 2 12 8q1 2-2 2H10q-3 0-2-2l12-8"
                fill="none"
                stroke="white"
                strokeWidth="2.7"
                strokeLinecap="round"
              />
            </svg>
            CoatBank
          </div>
          <nav>
            {(Object.keys(names) as Name[])
              .slice(0, local && ready ? 4 : 3)
              .map((n) => (
                <button
                  key={n}
                  aria-current={name === n}
                  onClick={() => setName(n)}
                >
                  {names[n]}
                </button>
              ))}
          </nav>
          <button
            className="fresh"
            aria-current={name === "fresh"}
            onClick={() => setName("fresh")}
          >
            <Plus /> Fresh drive
          </button>
        </div>
      </header>
      <main className="wrap">
        {ready ? (
          <Board key={name} name={name} />
        ) : error ? (
          <button onClick={() => location.reload()}>{error} Retry</button>
        ) : (
          "Loading CoatBank…"
        )}
      </main>
    </>
  );
}

function Board({ name }: { name: Name }) {
  const [d, set] = state<Drive>(),
    [preview, show] = state<Drive>(),
    [pending, setPending] = state<Job>(),
    [busy, work] = state(false);
  const [msg, say] = state(""),
    [error, fail] = state(""),
    [retry, queue] = state<Job[]>(() =>
      JSON.parse(sessionStorage.getItem(name) || "[]"),
    );
  const [evidence, log] = state<Obj[]>([]),
    [results, race] = state<Obj[]>([]),
    [adding, add] = state(false);
  const [batch, setBatch] = state<string[]>([]);
  const [tags, numberTags] = state<string[]>([]);
  const [size, choose] = state("L"),
    [tag, label] = state<string | null>(null),
    [point, place] = state(points[0]),
    [draft, parse] = state(""),
    [mode, setMode] = state("");
  const [pref, prefer] = state("S"),
    [also, accept] = state<Obj>({});
  const [desk, openDesk] = state<{ slot: string; tag: string }>();
  const [offline, disconnected] = state(!navigator.onLine);
  const [carrier, setCarrier] = state(0);
  useEffect(() => {
    let live = true;
    const poll = async () => {
      if (!navigator.onLine) {
        disconnected(true);
        return;
      }
      if (!d || busy || !local) return;
      try {
        const data = await api(name);
        if (!live) return;
        disconnected(false);
        if (data.version > d.version) {
          set(data);
          show(undefined);
          setPending(undefined);
          route(undefined);
          ask(null);
          say("Drive updated. Review the latest plan.");
        }
      } catch {
        if (live) disconnected(true);
      }
    };
    const off = () => disconnected(true);
    const id = setInterval(poll, 4000);
    window.addEventListener("offline", off);
    window.addEventListener("online", poll);
    return () => {
      live = false;
      clearInterval(id);
      window.removeEventListener("offline", off);
      window.removeEventListener("online", poll);
    };
  }, [d, busy]);
  const [proposal, route] = state<Obj | null>();
  const [compare, showComparison] = state(false);
  const [inquiry, ask] = state<string | null>(null);
  const side = useRef<HTMLElement>(null);
  const storage = (jobs: Job[]) => {
    sessionStorage.setItem(name, JSON.stringify(jobs));
    queue(jobs);
  };
  async function reviewRoute() {
    work(true);
    fail("");
    say("");
    try {
      route((await api(name + "/route", { version: d!.version }, 1)).offer);
    } catch (e: any) {
      notice(e);
      await load().catch(() => {});
    } finally {
      work(false);
    }
  }
  async function load() {
    route(undefined);
    const data = await api(name);
    set((old) => (old && old.version > data.version ? old : data));
    return data;
  }
  async function refresh() {
    fail("");
    work(true);
    try {
      await load();
      show(undefined);
      setPending(undefined);
      say("Saved plan loaded.");
    } catch (e: any) {
      fail(e.message);
    } finally {
      work(false);
    }
  }
  useEffect(() => {
    load().catch((e) => fail(e.message));
  }, []);
  function notice(e: any) {
    fail(
      e.status === 401
        ? "Session expired. Sign in or retry."
        : e.message || "Connection lost. Retry.",
    );
  }
  const scroll = () =>
    setTimeout(() => {
      if (window.innerWidth < 850)
        side.current?.scrollIntoView({ block: "start" });
    }, 50);
  async function review(intent: Obj) {
    work(true);
    fail("");
    say("");
    try {
      let proposal;
      try {
        proposal = await api(name + "/preview", intent);
      } catch (e: any) {
        if (e.status !== 409) throw e;
        const current = await load();
        if (current.version === intent.version) throw e;
        intent = { ...intent, version: current.version };
        proposal = await api(name + "/preview", intent);
        say("The drive changed. Check this updated preview.");
      }
      setPending(job(intent));
      show(proposal);
      scroll();
    } catch (e: any) {
      notice(e);
    } finally {
      work(false);
    }
  }
  async function save(jobs: Job[], dual = false) {
    work(true);
    fail("");
    say("");
    storage(jobs);
    const unfinished: Job[] = [];
    const outcomes = await Promise.all(
      jobs.map(async (j) => {
        try {
          const res = await api(name + "/save", j.intent, j.who, j.key);
          return { ...res, who: j.who, tag: j.intent.tag, ok: true };
        } catch (e: any) {
          if (!e.status || e.status >= 500 || e.status === 401)
            unfinished.push(j);
          return { who: j.who, tag: j.intent.tag, error: e, ok: false };
        }
      }),
    );
    storage(unfinished);
    log(outcomes.filter((o) => o.ok));
    if (dual)
      race((prev) =>
        jobs.length === 2
          ? outcomes
          : prev.map((o) => outcomes.find((x) => x.who === o.who) || o),
      );
    const first = outcomes[0],
      a = jobs[0].intent;
    try {
      const current = await load();
      if (unfinished.length) {
        show(undefined);
        setPending(undefined);
        fail(
          first.error?.status === 401
            ? "Session expired. Sign in or retry."
            : "Reply lost or delayed. Check the saved action before continuing.",
        );
      } else if (first.ok || dual) {
        if (!dual && window.innerWidth < 850) window.scrollTo(0, 0);
        show(undefined);
        setPending(undefined);
        add(false);
        label(null);
        parse("");
        setMode("");
        setBatch([]);
        accept({});
        if (a.op === "reset") race([]);
        const text: Obj = {
          donate: "Donation saved",
          bundle: "Tagged donation saved",
          request: "Request added",
          escalate: "Urgency updated",
          claim: "Reserved at hub for five minutes",
          deliver: "Delivery recorded",
          reset: "Sample reset",
          cancel_stop: "Destination D cancelled",
          start_return: "Return started",
          reroute: "New destination confirmed",
          receive: "Physical return confirmed",
        };
        say(
          dual
            ? "Claim results loaded."
            : first.replay
              ? "Original result recovered. No second write."
              : text[a.op] + ".",
        );
      } else if (
        first.error.status === 409 &&
        a.version !== undefined &&
        a.version !== current.version &&
        ["request", "donate", "escalate", "bundle"].includes(a.op)
      ) {
        show(undefined);
        await review({ ...a, version: current.version });
        say("The drive changed. Review the updated preview before saving.");
      } else notice(first.error);
    } catch (e: any) {
      notice(e);
    }
    work(false);
  }
  const both = (same: boolean) => {
    const tags = entries(d!.j).filter(([, j]) => j.status === "PLANNED");
    save(
      [0, 1].map((i) => {
        const [tag, j] = tags[same ? 0 : i];
        return job({ op: "claim", tag, slot: j.slot }, i);
      }),
      true,
    );
  };
  async function interpret() {
    work(true);
    fail("");
    setMode("");
    setBatch([]);
    try {
      const out = await api(name + "/parse", { message: draft });
      if (out.sizes?.length > 1) {
        setBatch(out.sizes);
        numberTags(out.sizes.map(() => ""));
        place(out.draft.point);
        setMode(
          out.mode + " · " + out.sizes.join(" + ") + " · " + out.draft.point,
        );
        return;
      }
      choose(out.draft.size);
      place(out.draft.point);
      setMode(out.mode + " · 1 × " + out.draft.size + " · " + out.draft.point);
    } catch (e: any) {
      notice(e);
    } finally {
      work(false);
    }
  }
  const status = (
    <div role="status">
      {busy
        ? "Working…"
        : error || msg || "Unresolved action. Retry to check its receipt."}
    </div>
  );
  const login = !local && (
    <form
      className="line"
      onSubmit={(e) => {
        e.preventDefault();
        tokens[0] = String(new FormData(e.currentTarget).get("token"));
        refresh();
      }}
    >
      <input
        type="password"
        name="token"
        aria-label="Access token"
        placeholder="Access token"
      />
      <button>Sign in</button>
    </form>
  );
  if (!d)
    return (
      <section className="panel space">
        {login}
        {error || "Loading drive…"}{" "}
        {error && <button onClick={refresh}>Retry</button>}
      </section>
    );
  const version = d.version,
    plan = assigned(d),
    total = entries(d.r).length,
    remaining = entries(d.r).filter(([s]) => !plan[s]);
  const js = entries(d.j),
    num = (s: string) => js.filter(([, j]) => j.status === s).length;
  const free = num("PLANNED"),
    locked = num("IN_TRANSIT") + num("RESERVED") + num("DELIVERED");
  const tagId = tag ?? next(d.j, "CB-"),
    block = offline || busy || !!retry.length;
  const focus =
    name === "delhi" && remaining.find(([, r]) => r.priority !== "Critical");
  const location = (
    <label>
      Collection point
      <select
        value={point}
        onChange={(e) => {
          place(e.target.value);
          setMode("");
          setBatch([]);
        }}
      >
        {points.map((p) => (
          <option key={p}>{p}</option>
        ))}
      </select>
    </label>
  );
  const list = [
    ...remaining.map(([s]) => [s, ""]),
    ...js.map(([k, j]) => [j.slot, k]),
  ];
  if (name === "three" || name === "rescue")
    list.sort(([a], [b]) => (a || "~").localeCompare(b || "~"));
  return (
    <>
      {offline && (
        <div role="alert" className="notice bad">
          Offline · read only. Reconnect to verify the latest drive.
        </div>
      )}
      {desk && (
        <Desk
          slot={desk.slot}
          tag={desk.tag}
          policy={policy}
          d={d}
          offline={offline}
          points={points}
          close={() => openDesk(undefined)}
          run={async (path, data, who, key) => {
            work(true);
            try {
              const out = await api(name + "/" + path, data, who, key);
              if (path === "save") {
                out.current = await load();
                log([out]);
                show(undefined);
                setPending(undefined);
                say("");
              }
              return out;
            } catch (e: any) {
              if (e.status === 409) await load();
              throw e;
            } finally {
              work(false);
            }
          }}
        />
      )}
      {inquiry !== null && (
        <AdviceSheet
          key={name + version + point + inquiry}
          pickup={inquiry ? { tag: inquiry, ...d.j[inquiry] } : undefined}
          load={() =>
            api(name + "/advice", { version, point, pickup: inquiry || null })
          }
          check={async () => (await api(name)).version === version}
          close={() => ask(null)}
          preview={(s) => {
            ask(null);
            choose(s);
            setMode("");
            setBatch([]);
            review({ op: "donate", size: s, point, tag: tagId, version });
          }}
        />
      )}
      <div className="title line">
        <div>
          <div className="eyebrow">
            <span className="dot" />
            {name === "fresh" ? "Your drive" : "Fictional sample"}
          </div>
          <h1>{names[name]}</h1>
        </div>
        <div className="tools line">
          {local && ["fresh", "delhi"].includes(name) && (
            <button
              className="outline"
              disabled={block}
              onClick={() => openDesk({ slot: "", tag: "" })}
            >
              Drive desk
            </button>
          )}
          {name === "three" && (
            <button onClick={() => showComparison(true)}>
              Compare results
            </button>
          )}
          {compare && <Comparison close={() => showComparison(false)} />}
          {!error && !retry.length && (
            <div className="success" role="status">
              {busy ? "Working…" : msg}
            </div>
          )}
          {local && name !== "fresh" && (
            <button
              disabled={block}
              onClick={() => save([job({ op: "reset", version })])}
            >
              <RotateCcw />
              Reset sample
            </button>
          )}
          {name !== "rescue" && (
            <button
              className="outline"
              disabled={block}
              onClick={() => {
                show(undefined);
                add(true);
                scroll();
              }}
            >
              <Plus />
              Add request
            </button>
          )}
        </div>
      </div>
      {(error || retry.length > 0) && (
        <div className={"notice line " + (error ? "bad" : "")}>
          {status}
          {retry.length > 0 ? (
            <button disabled={busy} onClick={() => save(retry, name === "two")}>
              <RefreshCw />
              Retry saved action
            </button>
          ) : error ? (
            <button onClick={refresh}>Reload</button>
          ) : null}
          {!local && error && login}
        </div>
      )}
      {name === "two" && local && (
        <section className="panel race space">
          <div className="line spread">
            <h2>
              <Users /> Claim test
            </h2>
            <div className="line">
              <button
                className="primary"
                disabled={block || free < 1}
                onClick={() => both(true)}
              >
                Claim the same jacket
              </button>
              <button
                className="outline"
                disabled={block || free < 2}
                onClick={() => both(false)}
              >
                Claim different jackets
              </button>
            </div>
          </div>
          <div className="cols">
            {[0, 1].map((i) => {
              const o = results.find((x) => x.who === i);
              return (
                <div className="actor" key={i}>
                  <strong>Volunteer {i + 1}</strong>{" "}
                  {o
                    ? o.ok
                      ? o.tag +
                        " claimed · " +
                        o.diagnostics.retries +
                        (o.diagnostics.retries === 1 ? " retry" : " retries")
                      : o.tag + " · " + o.error.message
                    : "Ready to claim"}
                  {o?.error?.alt && (
                    <p>
                      Try {o.error.alt.tag} · {o.error.alt.size} for{" "}
                      {o.error.alt.slot}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
          <Evidence data={evidence} />
        </section>
      )}
      <div className="layout">
        <section className="panel packing">
          <div className="space">
            <div className="line spread">
              <h2>
                <ClipboardList />
                Packing list
              </h2>
              <button
                aria-label="Refresh saved plan"
                onClick={refresh}
                disabled={busy}
              >
                <RefreshCw />
              </button>
            </div>
            <div className="match line">
              <b>
                {count(d)} of {total} matched
              </b>
              <div className="progress">
                {Array.from({ length: Math.min(total, 40) }, (_, i) => (
                  <i
                    key={i}
                    className={
                      i < (count(d) * Math.min(total, 40)) / total
                        ? "filled"
                        : ""
                    }
                  />
                ))}
              </div>
            </div>
            {local && name === "fresh" && (
              <label>
                Reserve as
                <select
                  value={carrier}
                  onChange={(e) => setCarrier(+e.target.value)}
                >
                  <option value="0">Volunteer 1</option>
                  <option value="1">Volunteer 2</option>
                </select>
              </label>
            )}
            <div className="stats line">
              <span>
                <Shirt />
                {free} planned
              </span>
              <span>
                <Truck />
                {num("IN_TRANSIT")}{" "}
                {num("DIVERTED") + num("RETURNING") ? "en route" : "in transit"}
              </span>
              {num("RESERVED") > 0 && <span>{num("RESERVED")} reserved</span>}
              <span>
                <PackageCheck />
                {num("DELIVERED")} delivered
              </span>
            </div>
          </div>
          <div className="integrity">
            <Check /> {d.inventory.total} tags checked · {d.inventory.hub} at
            hub · {d.inventory.carried} carried · {d.inventory.delivered}{" "}
            delivered
          </div>
          <div className="row headers">
            <span>Jacket</span>
            <span>Request</span>
            <span>Next step</span>
          </div>
          {!list.length && (
            <div className="space">
              No requests yet. Add a request or try a donation.
            </div>
          )}
          {list.map(([s, k]) => {
            const j = d.j[k],
              r = d.r[s],
              transit = j?.status === "IN_TRANSIT";
            return (
              <div
                key={k || "wait-" + s}
                className={"row " + (!j ? "waiting" : "")}
              >
                <div className="line">
                  {j ? (
                    <>
                      <Jacket size={j.size} />
                      <div>
                        <strong>{k}</strong>
                        <small>Size {j.size}</small>
                      </div>
                    </>
                  ) : (
                    <>
                      <div className="empty">
                        <Shirt />
                      </div>
                      <div>
                        <strong>Waiting</strong>
                        <small>Size {r.preferred}</small>
                      </div>
                    </>
                  )}
                </div>
                {r ? (
                  <div>
                    <strong>
                      {s} <em>{r.priority}</em>
                    </strong>
                    <small>
                      {name === "delhi" || name === "fresh"
                        ? r.point + " · "
                        : ""}
                      {r.preferred}
                      {Object.keys(r.fit)
                        .filter((x) => x !== r.preferred)
                        .map((x) => " or " + x)}
                      {entries(r.fit).length === 1 ? " only" : ""}
                    </small>
                    {local && ["fresh", "delhi"].includes(name) && (
                      <button
                        className="minor"
                        disabled={block}
                        onClick={() => openDesk({ slot: s, tag: k })}
                      >
                        Change need
                      </button>
                    )}
                  </div>
                ) : (
                  <strong>
                    {["DIVERTED", "RETURNING"].includes(j.status)
                      ? j.status === "DIVERTED"
                        ? "Awaiting destination"
                        : "Return pending"
                      : "Unassigned"}
                  </strong>
                )}
                <div className="action">
                  {!j ? (
                    r.priority === "Critical" ? (
                      <span>Critical</span>
                    ) : name === "three" || name === "rescue" ? (
                      <span>
                        <Clock3 />
                        Waiting
                      </span>
                    ) : (
                      <button
                        disabled={block}
                        onClick={() =>
                          review({ op: "escalate", slot: s, version })
                        }
                      >
                        Escalate
                      </button>
                    )
                  ) : (j.status === "DIVERTED" || j.status === "RETURNING") &&
                    name !== "rescue" ? (
                    <button
                      className="outline"
                      disabled={block}
                      onClick={() => openDesk({ slot: "", tag: k })}
                    >
                      Review custody
                    </button>
                  ) : !s ? (
                    <span>
                      {j.status === "DIVERTED"
                        ? "With volunteer"
                        : j.status === "RETURNING"
                          ? "Returning"
                          : "Available"}
                    </span>
                  ) : transit || j.status === "RESERVED" ? (
                    <>
                      <small>
                        <LockKeyhole />
                        {j.holder} · {transit ? "In transit" : "At hub"}
                      </small>
                      <button
                        className="claim"
                        disabled={block}
                        onClick={() => openDesk({ slot: "", tag: k })}
                      >
                        {transit ? "Handover" : "Pickup"}
                      </button>
                    </>
                  ) : j.status === "DELIVERED" ? (
                    <span>
                      <Check />
                      Delivered
                    </span>
                  ) : (
                    <>
                      <button
                        disabled={block || !!preview}
                        className="claim"
                        onClick={() =>
                          save([job({ op: "claim", tag: k, slot: s }, carrier)])
                        }
                      >
                        Claim <ArrowRight />
                      </button>
                      {!transit && (
                        <button
                          className="minor pickup"
                          disabled={block || !!preview}
                          onClick={() => ask(k)}
                        >
                          Preview pickup
                        </button>
                      )}
                    </>
                  )}
                </div>
                {!j && d.shortages[s] && (
                  <p className="why">{d.shortages[s]}</p>
                )}
              </div>
            );
          })}
        </section>
        <aside ref={side}>
          {name === "rescue" ? (
            <RoutePanel
              d={d}
              offer={proposal}
              block={block}
              propose={reviewRoute}
              commit={(op, who) =>
                save([
                  job(
                    {
                      op,
                      version,
                      tag: "CB-003",
                      ...(op === "reroute"
                        ? { assignments: proposal!.assignments }
                        : {}),
                    },
                    who,
                  ),
                ])
              }
            />
          ) : preview && pending ? (
            <Preview
              d={d}
              p={preview}
              intent={pending.intent}
              block={block}
              confirm={() => save([pending])}
              cancel={() => {
                show(undefined);
                say("Preview cancelled. Saved plan unchanged.");
              }}
            />
          ) : adding ? (
            <form
              className="panel space stack"
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                review({
                  op: "request",
                  slot: f.get("slot"),
                  count: Number(f.get("count")),
                  priority: f.get("priority"),
                  preferred: pref,
                  point,
                  version,
                  alternate: sizes.filter((x) => also[x] === 1),
                  fallback: sizes.filter((x) => also[x] === 2),
                });
              }}
            >
              <div className="line spread">
                <h2>Add request</h2>
                <button
                  type="button"
                  aria-label="Cancel request"
                  onClick={() => add(false)}
                >
                  <X />
                </button>
              </div>
              <div className="cols">
                <label>
                  Anonymous ID
                  <input
                    name="slot"
                    defaultValue={next(d.r, "R-")}
                    required
                    pattern="[A-Za-z0-9\-]{1,20}"
                  />
                </label>
                <label>
                  Priority
                  <select name="priority">
                    <option>Standard</option>
                    <option>High</option>
                    <option>Critical</option>
                  </select>
                </label>
              </div>
              <label>
                Jackets needed
                <input
                  name="count"
                  type="number"
                  min="1"
                  max="1200"
                  defaultValue="1"
                  required
                />
              </label>
              <label>
                Destination
                <select value={point} onChange={(e) => place(e.target.value)}>
                  {points.map((p) => (
                    <option key={p}>{p}</option>
                  ))}
                </select>
              </label>
              <label>
                Preferred size
                <select
                  value={pref}
                  onChange={(e) => {
                    prefer(e.target.value);
                    accept({});
                  }}
                >
                  {sizes.map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
              <fieldset>
                <legend>Also accepts · tap to cycle</legend>
                <small>
                  Once for alternate, twice for fallback, again to remove.
                </small>
                <div className="choices">
                  {sizes
                    .filter((x) => x !== pref)
                    .map((x) => (
                      <button
                        type="button"
                        className={also[x] ? "selected" : ""}
                        key={x}
                        onClick={() =>
                          accept({ ...also, [x]: ((also[x] || 0) + 1) % 3 })
                        }
                      >
                        {x}
                        {also[x] ? " +" + also[x] : ""}
                      </button>
                    ))}
                </div>
              </fieldset>
              <button disabled={block} className="primary">
                Preview request <ArrowRight />
              </button>
            </form>
          ) : (
            <>
              {focus && (
                <div className="panel space stack urgent">
                  <h2>Urgent request</h2>
                  <p>
                    {focus[0]} · {focus[1].point} accepts{" "}
                    {Object.keys(focus[1].fit).join(" or ")}. {locked}{" "}
                    destinations protected.
                  </p>
                  <button
                    className="primary"
                    disabled={block}
                    onClick={() =>
                      review({ op: "escalate", version, slot: focus[0] })
                    }
                  >
                    Make {focus[0]} critical <ArrowRight />
                  </button>
                </div>
              )}
              <section className="panel donate">
                <div className="intro">
                  <div>
                    <h2>Try a donation</h2>
                    <p>
                      {name === "three" &&
                      remaining.length === 1 &&
                      Object.keys(remaining[0][1].fit).join() === "S"
                        ? "The last person needs a small. Should we take a " +
                          {
                            L: "large",
                            M: "medium",
                            S: "small",
                            XL: "size XL",
                            XS: "size XS",
                            XXL: "size XXL",
                          }[size] +
                          "?"
                        : "Check where one jacket can go before you save it."}
                    </p>
                  </div>
                  <Jacket big size={size} />
                </div>
                <form
                  className="space stack"
                  onSubmit={(e) => {
                    e.preventDefault();
                    review({ op: "donate", size, point, tag: tagId, version });
                  }}
                >
                  <fieldset>
                    <legend>Jacket size</legend>
                    <div className="choices">
                      {sizes.map((x) => (
                        <button
                          type="button"
                          aria-pressed={x === size}
                          key={x}
                          onClick={() => {
                            choose(x);
                            setMode("");
                            setBatch([]);
                          }}
                        >
                          {x}
                        </button>
                      ))}
                    </div>
                  </fieldset>
                  <div className="fields">
                    <label>
                      Jacket tag
                      <input
                        required
                        value={tagId}
                        maxLength={20}
                        onFocus={(e) => e.target.select()}
                        onChange={(e) => label(e.target.value.toUpperCase())}
                      />
                    </label>
                    {location}
                  </div>
                  <button
                    className="primary"
                    disabled={block || batch.length > 1}
                  >
                    Preview match <ArrowRight />
                  </button>
                  <button
                    className="outline"
                    type="button"
                    disabled={block}
                    onClick={() => ask("")}
                  >
                    Which sizes would help?
                  </button>
                </form>
                <details className="intake">
                  <summary>
                    <MessageSquareText />
                    English / Hinglish intake
                    <ChevronDown />
                  </summary>
                  <div className="stack">
                    <input
                      aria-label="Donation message"
                      placeholder="Kashmere Gate pe 1 L jacket aaya hai"
                      value={draft}
                      onChange={(e) => {
                        parse(e.target.value);
                        setMode("");
                        setBatch([]);
                      }}
                    />
                    <button
                      className="outline"
                      disabled={block || !draft}
                      onClick={interpret}
                    >
                      Read message
                    </button>
                    <strong>{mode}</strong>
                    {mode && batch.length > 1 && (
                      <>
                        <p>Check each jacket and enter its physical tag.</p>
                        {batch.map((s, i) => (
                          <label key={i}>
                            Tag {i + 1} · {s}
                            <input
                              maxLength={20}
                              value={tags[i]}
                              onChange={(e) =>
                                numberTags(
                                  tags.map((v, n) =>
                                    n === i
                                      ? e.target.value.trim().toUpperCase()
                                      : v,
                                  ),
                                )
                              }
                            />
                          </label>
                        ))}
                        <button
                          className="primary"
                          disabled={
                            block ||
                            new Set(tags).size !== tags.length ||
                            tags.some((x) => !x)
                          }
                          onClick={() =>
                            review({
                              op: "bundle",
                              point,
                              items: Object.fromEntries(
                                tags.map((x, i) => [x, batch[i]]),
                              ),
                              version,
                            })
                          }
                        >
                          Preview tagged donation
                        </button>
                      </>
                    )}
                  </div>
                </details>
              </section>
            </>
          )}
          {name !== "two" && <Evidence data={evidence} />}
          {["fresh", "delhi"].includes(name) && (
            <small>
              Last saved {new Date(d.updated_at * 1000).toLocaleTimeString()} ·
              refresh every 4s
            </small>
          )}
          <footer>
            Saved plan · v{version} · {d.transactions} transactions
          </footer>
        </aside>
      </div>
    </>
  );
}

function RoutePanel({
  d,
  offer,
  block,
  propose,
  commit,
}: {
  d: Drive;
  offer?: Obj | null;
  block: boolean;
  propose: () => void;
  commit: (op: string, who: number) => void;
}) {
  const coat = d.j["CB-003"],
    total = entries(d.r).length;
  const rerouted =
    !d.returned && coat.status === "IN_TRANSIT" && coat.slot !== "D";
  const returning = coat.status === "RETURNING",
    diverted = coat.status === "DIVERTED";
  return (
    <section className="panel space stack route">
      <div className="eyebrow">
        Local exercise ·{" "}
        {returning || !d.cancelled
          ? "Hub desk"
          : diverted
            ? "Carrier review"
            : "Packing list"}
      </div>
      {!d.cancelled && coat.status === "DELIVERED" ? (
        <h2>D received the jacket</h2>
      ) : !d.cancelled ? (
        <>
          <h2>Delivery to D</h2>
          <p>
            Volunteer 2 is carrying the large jacket to Yamuna Shelter. Request
            C still needs a small.
          </p>
          <div className="compare">
            <b>CB-003 · L → D</b>
            <br />
            In transit · Volunteer 2
          </div>
          <button
            className="primary"
            disabled={block || coat.status !== "IN_TRANSIT"}
            onClick={() => commit("cancel_stop", 2)}
          >
            Record cancellation from D
          </button>
        </>
      ) : (
        <>
          <h2>
            {returning
              ? "On the way back"
              : diverted
                ? "D cancelled mid-route"
                : rerouted
                  ? "Reroute confirmed"
                  : coat.status === "DELIVERED"
                    ? "Delivery recorded"
                    : "Return received"}
          </h2>
          <p>
            D is closed · {total} active requests.{" "}
            {diverted || returning ? "Volunteer 2 still holds CB-003." : ""}
          </p>
          {diverted &&
            (offer === undefined ? (
              <>
                <div className="compare">
                  <b>
                    {count(d)} of {total} active requests matched
                  </b>
                  <br />
                  The large is off the packing table.
                </div>
                <button disabled={block} className="primary" onClick={propose}>
                  Find a new destination <ArrowRight />
                </button>
              </>
            ) : offer ? (
              <div className="proposal">
                <strong>
                  {count(d)} of {total} → {count(d) + offer.gain} of {total}{" "}
                  active matches
                </strong>
                <p>
                  {offer.point} · {offer.km} km from hub · sample route
                </p>
                <Chain moves={offer.moves} />
                <p>{offer.changed} packing changes · No new donation</p>
                <button
                  className="primary"
                  disabled={block || offer.version !== d.version}
                  onClick={() => commit("reroute", 1)}
                >
                  Accept as Volunteer 2 <Check />
                </button>
              </div>
            ) : (
              <p>
                No eligible stop on this route. Return the jacket to the hub.
              </p>
            ))}
          {diverted && (
            <button
              className="outline"
              disabled={block}
              onClick={() => commit("start_return", 1)}
            >
              Start return
            </button>
          )}
          {returning && (
            <>
              <p>
                Keep this jacket off the list until it physically arrives at
                Kashmere Gate.
              </p>
              <button
                className="primary"
                disabled={block}
                onClick={() => commit("receive", 2)}
              >
                Hub · Confirm physical receipt
              </button>
            </>
          )}
          {rerouted && (
            <div className="compare">
              <b>CB-003 · L → {coat.slot}</b>
              <br />
              Volunteer 2 · In transit to {d.r[coat.slot].point}
            </div>
          )}
        </>
      )}
      <div className="register">
        <Check /> {d.inventory.total} tags accounted for
      </div>
      <small>
        {d.inventory.hub} at hub · {d.inventory.carried} with volunteers ·{" "}
        {d.inventory.delivered} delivered
      </small>
    </section>
  );
}

function Evidence({ data }: { data: Obj[] }) {
  if (!data.length) return null;
  return (
    <details
      className="evidence"
      key={data.map((o) => o.result.version).join("-")}
    >
      <summary>
        <Database />
        Transaction evidence <ChevronDown />
      </summary>
      {data.map((o, i) => {
        const x = o.diagnostics;
        return (
          <div key={i}>
            <strong>
              {x.database} · {x.tool || o.result.op}
            </strong>
            <p>
              {x.actions.join(" + ")} · {x.mode} · v
              {x.versions?.join(" → ") || o.result.version} · {x.retries}{" "}
              {x.retries === 1 ? "retry" : "retries"} · {x.elapsed_ms} ms
            </p>
            {x.drive_bytes && (
              <p>
                Drive {x.drive_bytes} B · Receipt {x.receipt_bytes} B
                (estimated)
              </p>
            )}
            <small>
              {x.mode !== "replay" && (
                <>
                  Read {x.read_ms} ms · Write {x.write_ms} ms · Backoff{" "}
                  {x.backoff_ms} ms
                  <br />
                  Setup {x.setup_ms} ms · Solve {x.solve_ms} ms · Rebuild{" "}
                  {x.rebuild_ms} ms
                  <br />
                </>
              )}
              {x.conditions?.join(" · ")} {x.reasons.join(" ")}
            </small>
          </div>
        );
      })}
    </details>
  );
}
function Preview({
  d,
  p,
  intent,
  confirm,
  cancel,
  block,
}: {
  d: Drive;
  p: Drive;
  intent: Obj;
  confirm: () => void;
  cancel: () => void;
  block: boolean;
}) {
  const moves = entries(p.j).filter(
    ([k, j]) => j.slot && d.j[k]?.slot !== j.slot,
  );
  const steps = [];
  let tag = intent.tag || moves[0]?.[0];
  while (moves.length) {
    const idx = Math.max(
      0,
      moves.findIndex(([k]) => k === tag),
    );
    const [k, j] = moves.splice(idx, 1)[0];
    steps.push([k, j.size, j.slot]);
    tag = assigned(d)[j.slot];
  }
  const n = entries(p.r).length,
    b = count(p),
    a = count(d),
    locked = entries(d.j).filter(([, j]) =>
      ["RESERVED", "IN_TRANSIT", "DELIVERED"].includes(j.status),
    );
  const del = intent.op === "escalate";
  return (
    <section className="panel space stack preview">
      <div className="eyebrow">Preview · Not saved</div>
      <h2>
        {a} of {entries(d.r).length} matched → {b} of {n} matched
      </h2>
      {intent.op === "donate" && (
        <>
          <strong>
            {intent.tag} · 1 × {intent.size} · {intent.point}
          </strong>
          {b === a && (
            <p>
              {!entries(d.r).some(([, r]) => intent.size in r.fit)
                ? "No request accepts " + intent.size + "."
                : locked.length && a < n
                  ? "The " +
                    locked[0][1].size +
                    " for " +
                    locked[0][1].slot +
                    " is locked. No additional request can be filled."
                  : "No additional request can be filled."}
            </p>
          )}
        </>
      )}
      {del && (
        <strong>
          Critical requests served {critical(d)} → {critical(p)} ·{" "}
          {locked.length} protected
        </strong>
      )}
      {intent.op === "bundle" && (
        <p>
          {intent.point} · {Object.keys(intent.items).length} jackets ·{" "}
          {Object.keys(intent.items)
            .map((k) => k + " (" + intent.items[k] + ")")
            .join(", ")}
        </p>
      )}
      {intent.op === "request" && (
        <p>
          {intent.slot} · {intent.count} jackets · {intent.priority} ·{" "}
          {intent.point} · Prefers {intent.preferred}. Alternates{" "}
          {intent.alternate.join(", ") || "none"}. Fallbacks{" "}
          {intent.fallback.join(", ") || "none"}.
        </p>
      )}
      {steps.length > 0 && (
        <div>
          <svg
            viewBox={"0 0 330 " + steps.length * 36}
            role="img"
            aria-label={steps
              .map(([k, x, s]) => k + " " + x + " to " + s)
              .join(", ")}
          >
            {steps.map(([k, x, s], i) => (
              <g key={k} transform={"translate(0 " + (36 * i + 18) + ")"}>
                <text x="0" y="5">
                  {x} · {k}
                </text>
                <path
                  d="M129 0h78m-7 -6 7 6-7 6"
                  stroke="#d95328"
                  strokeWidth="2"
                  fill="none"
                />
                <circle
                  className="travel"
                  style={{ animationDelay: i * 0.7 + "s" }}
                  r="4"
                  cx="130"
                  fill="#de592e"
                />
                <text x="218" y="5">
                  Request {s}
                </text>
              </g>
            ))}
          </svg>
          <small>{steps.map(([, x, s]) => x + " to " + s).join(" · ")}</small>
        </div>
      )}
      <strong>
        {p.last.changed} assignment{p.last.changed === 1 ? "" : "s"} changed
      </strong>
      {intent.op === "donate" && (
        <div className="compare">
          <b>
            Direct assignment {p.last.direct}/{n} · CoatBank {b}/{n}
          </b>
          <small>
            Extra matches from rearranging this donation{" "}
            <b>+{b - p.last.direct}</b>
          </small>
        </div>
      )}
      {intent.op === "donate" &&
        steps.length === 3 &&
        b > a &&
        entries(d.r).filter(([, r]) => intent.size in r.fit).length === 1 &&
        Object.keys(d.r[steps[2][2]].fit).length === 1 && (
          <p className="reason">
            Only {steps[0][2]} accepts {intent.size}. To free {steps[2][1]} for{" "}
            {steps[2][2]}, {steps[1][2]} needs {steps[0][2]}’s {steps[1][1]}.
            One change falls short.
          </p>
        )}
      {del && (
        <p>
          {steps
            .map(
              ([k, , s]) =>
                k + " moves from " + d.j[k]?.slot + " to " + s + ". ",
            )
            .join("")}
          <br />
          Waiting after this change ·{" "}
          {entries(p.r)
            .filter(([s]) => !assigned(p)[s])
            .map(([s]) => s)
            .join(", ")}
          <br />
          Protected · {locked.map(([k, j]) => k + " to " + j.slot).join(", ")}
        </p>
      )}
      <div className="line">
        <button disabled={block} className="outline" onClick={cancel}>
          Cancel
        </button>
        <button className="primary grow" disabled={block} onClick={confirm}>
          <Check />
          Confirm{" "}
          {intent.op === "bundle"
            ? "tagged donation"
            : intent.op === "donate"
              ? "donation"
              : del
                ? "urgency"
                : "request"}
        </button>
      </div>
    </section>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
