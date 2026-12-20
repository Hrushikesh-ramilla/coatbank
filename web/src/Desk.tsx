import { useState, useEffect, useRef } from "react";
type Obj = Record<string, any>;
export function Desk({
  d,
  slot,
  tag,
  points,
  run,
  close,
  policy,
  offline,
}: {
  d: Obj;
  slot: string;
  tag: string;
  points: string[];
  run: (path: string, data: Obj, who: number, key?: string) => Promise<any>;
  close: () => void;
  policy: string;
  offline: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const jackets = Object.keys(d.j);
  const slots = Object.keys(d.r);
  const root = (s: string) => d.r[s].group || s;
  const members =
    slot && d.r[slot] ? slots.filter((s) => root(s) === root(slot)) : [];
  const [editing, edit] = useState(true);
  const [qty, setQty] = useState(members.length);
  const [item, pick] = useState(tag);
  const [who, login] = useState(0);
  const [draft, preview] = useState<Obj>();
  const [offer, propose] = useState<Obj | null>();
  const [busy, wait] = useState(false);
  const [message, say] = useState("");
  const [report, enter] = useState("");
  const [pending, keep] = useState<Obj>();
  const [hi, lang] = useState(false);
  const t = (a: string, b: string) => (hi ? b : a);
  const j = d.j[item],
    r = d.r[j?.slot],
    doc = d.reports?.[j?.manifest];
  const version = d.version;
  const labels = [
    "Volunteer 1",
    "Volunteer 2",
    "Hub",
    ...points.map((p) => "Shelter · " + p),
  ];
  const expected =
    doc?.expected ||
    jackets.filter(
      (k) =>
        d.j[k].status === "IN_TRANSIT" &&
        !d.j[k].manifest &&
        d.j[k].holder === j?.holder &&
        d.r[d.j[k].slot].point === r?.point,
    );
  const surplus = jackets.filter((k) => d.j[k].status === "DIVERTED");
  const directed = jackets.filter((k) => d.j[k].status === "IN_TRANSIT");
  const last = useRef(version);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  useEffect(() => {
    if (last.current !== version) {
      last.current = version;
      preview(undefined);
      propose(undefined);
      enter("");
      setQty(members.length);
      say("Drive updated. Review the latest plan.");
    }
  }, [version]);
  function choose(k: string) {
    pick(k);
    say("");
    propose(undefined);
    preview(undefined);
    enter("");
  }
  async function act(path: string, body: Obj, retry?: Obj) {
    wait(true);
    say("");
    const key = retry?.key || crypto.randomUUID();
    const actor = retry?.actor ?? who;
    const data = retry?.data || { version, ...body };
    try {
      const out = await run(path, data, actor, key);
      if (path === "preview") preview(out);
      else if (path === "route") propose(out.offer);
      else {
        last.current = out.current.version;
        keep(undefined);
        preview(undefined);
        propose(undefined);
        enter("");
        const change = out.current.change;
        if (data.op === "need") {
          setQty(change.after);
          edit(false);
          pick(change.surplus[0] || change.kept[0] || "");
        }
        const result: Obj = {
          need: "Demand updated",
          reroute: "New destination accepted",
          start_return: "Return pending · still with carrier",
          receive: "Hub received jacket",
          report: "Report saved",
          reconcile: "Independent recount required",
          pickup: "Pickup confirmed",
        };
        say(
          (out.replay ? "Saved result recovered" : result[data.op]) +
            " · v" +
            out.current.version,
        );
      }
    } catch (e: any) {
      if (
        path === "save" &&
        (!e.status || e.status >= 500 || e.status === 401)
      ) {
        keep({ data, key, actor });
        say("Reply unavailable. Check this action before continuing.");
      } else {
        keep(undefined);
        say(
          (e.status === 403
            ? policy + " · " + labels[actor] + " denied · "
            : "") +
            e.message +
            " · v" +
            version,
        );
      }
    } finally {
      wait(false);
    }
  }
  const save = (op: string, more: Obj = {}) =>
    act("save", { op, tag: item, ...more });
  const inv = d.inventory;
  const change = draft?.change;
  const held = jackets.filter((k) =>
    ["RESERVED", "IN_TRANSIT", "DIVERTED", "RETURNING"].includes(d.j[k].status),
  );
  const disabled = busy || !!pending || offline;
  return (
    <dialog
      className="desk"
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy && !pending) close();
      }}
    >
      <div className="line spread">
        <div className="eyebrow">
          Local role-play · {policy} · v{version}
        </div>
        <div>
          <button onClick={() => lang(!hi)}>
            {hi ? "English" : "हिंदी · आंशिक"}
          </button>
          <button disabled={!!pending || busy} onClick={close}>
            Close
          </button>
        </div>
      </div>
      <h2>{t("Custody & demand", "जैकेट और ज़रूरत")}</h2>
      <div className="balance">
        {inv.total} {t("tags checked", "टैग जाँचे")} · {inv.hub}{" "}
        {t("at hub", "केंद्र पर")} · {inv.carried}{" "}
        {t("with volunteers", "स्वयंसेवकों के पास")} · {inv.delivered}{" "}
        {t("delivered", "पहुंचाए गए")}
      </div>
      <div className="line spread">
        <label>
          {t("Acting as", "भूमिका")}
          <select
            aria-label="Acting as"
            disabled={busy || !!pending}
            value={who}
            onChange={(e) => {
              login(+e.target.value);
              enter("");
              say("");
            }}
          >
            {labels.map((x, i) => (
              <option value={i} key={x}>
                {x}
              </option>
            ))}
          </select>
        </label>
        <div
          role="status"
          className={message.includes("denied") ? "denied" : ""}
        >
          {offline ? t("Offline · read only", "ऑफ़लाइन · केवल पढ़ें") : message}
        </div>
        {pending && (
          <button
            disabled={offline || busy}
            onClick={() => act("save", {}, pending)}
          >
            Retry same action
          </button>
        )}
      </div>
      <fieldset disabled={disabled}>
        {members.length > 0 && editing && (
          <section>
            <div className="line spread">
              <strong>
                {root(slot)} · {d.r[slot].point} · {d.r[slot].preferred}
              </strong>
              <b>
                {t("Current need", "अभी चाहिए")} · {members.length}
              </b>
            </div>
            <div className="line">
              <label>
                {t("New count", "नई संख्या")}
                <input
                  type="number"
                  aria-label="New count"
                  min="0"
                  max="1200"
                  value={qty}
                  onChange={(e) => {
                    preview(undefined);
                    setQty(+e.target.value);
                  }}
                />
              </label>
              <button
                className="outline"
                disabled={qty === members.length}
                onClick={() => act("preview", { op: "need", slot, count: qty })}
              >
                {t("Preview change", "बदलाव देखें")}
              </button>
            </div>
            {change && (
              <div className="cut">
                <h2>
                  {change.point} · {change.before} → {change.after}
                </h2>
                <p>Keep this stop · {change.kept.join(", ") || "None"}</p>
                <p>
                  With volunteer · awaiting destination ·{" "}
                  {change.surplus.join(", ") || "None"}
                </p>
                {!!change.released.length && (
                  <p>Released at hub · {change.released.join(", ")}</p>
                )}
                <button
                  className="primary"
                  onClick={() => act("save", { op: "need", slot, count: qty })}
                >
                  {t("Confirm change", "बदलाव दर्ज करें")}
                </button>
              </div>
            )}
          </section>
        )}
        {!change && (
          <>
            {!!held.length && (
              <section className="manifest">
                {held.map((k) => {
                  const coat = d.j[k];
                  return (
                    <button
                      key={k}
                      aria-pressed={k === item}
                      onClick={() => choose(k)}
                    >
                      <b>
                        {k} · {coat.size}
                      </b>
                      <span>{coat.holder}</span>
                      <strong>
                        {coat.status === "DIVERTED"
                          ? t("Awaiting destination", "निर्देश की प्रतीक्षा")
                          : coat.status === "RETURNING"
                            ? t("Return pending", "वापसी बाकी")
                            : (coat.status === "RESERVED"
                                ? "Reserved · "
                                : "") + d.r[coat.slot].point}
                      </strong>
                    </button>
                  );
                })}
              </section>
            )}
            {j && (
              <section className="case">
                <div className="line spread">
                  <b>
                    {item} · {j.size}
                  </b>
                  <span>
                    {directed.length} en route · {surplus.length} awaiting
                    destination
                  </span>
                </div>
                {j.status === "RESERVED" && (
                  <>
                    <p>
                      At hub · hold until{" "}
                      {new Date(j.until * 1000).toLocaleTimeString()}
                    </p>
                    <button
                      className="primary"
                      onClick={() => save("pickup", { lease: j.lease })}
                    >
                      {t("Confirm pickup", "जैकेट ली")}
                    </button>
                  </>
                )}
                {j.status === "DIVERTED" && (
                  <>
                    {offer === undefined ? (
                      <button
                        className="primary"
                        onClick={() => act("route", { tag: item })}
                      >
                        {t("Find a new destination", "नई जगह खोजें")}
                      </button>
                    ) : offer === null ? (
                      <p>No additional match on this sample route.</p>
                    ) : (
                      <>
                        <h2>
                          {offer.old} → {offer.point}
                        </h2>
                        <p>
                          {Object.keys(offer.assignments).length - offer.gain} →{" "}
                          {Object.keys(offer.assignments).length} of{" "}
                          {slots.length} matched · simulated route
                        </p>
                        {offer.moves.map((x: Obj) => (
                          <p key={x.tag}>
                            {x.tag} · {x.size} → {x.slot} · {d.r[x.slot].point}
                          </p>
                        ))}
                        <button
                          className="primary"
                          onClick={() =>
                            save("reroute", { assignments: offer.assignments })
                          }
                        >
                          {t("Accept new stop", "नई जगह स्वीकारें")}
                        </button>
                      </>
                    )}
                    <button
                      className="outline"
                      onClick={() => save("start_return")}
                    >
                      {t("Start return", "वापसी शुरू करें")}
                    </button>
                  </>
                )}
                {j.status === "RETURNING" && (
                  <>
                    <p>
                      Still with {j.holder}. Confirm only when physically
                      received.
                    </p>
                    <button className="primary" onClick={() => save("receive")}>
                      {t("Confirm hub receipt", "केंद्र पर प्राप्त")}
                    </button>
                  </>
                )}
                {j.status === "IN_TRANSIT" && (
                  <>
                    <b>
                      {t("Independent handover", "अलग-अलग पुष्टि")} · {r.point}{" "}
                      · {expected.join(", ")}
                    </b>
                    {doc?.mismatch ? (
                      <>
                        <p className="denied">
                          Discrepancy · carrier reported{" "}
                          {doc.sent.join(", ") || "none"} · shelter reported{" "}
                          {doc.received.join(", ") || "none"}. Custody
                          unchanged.
                        </p>
                        <button
                          onClick={() => save("reconcile")}
                          className="outline"
                        >
                          Hub · Start recount
                        </button>
                      </>
                    ) : (
                      <>
                        <p>
                          {doc?.carrier
                            ? "Carrier submitted"
                            : "Awaiting carrier"}{" "}
                          ·{" "}
                          {doc?.shelter
                            ? "Shelter submitted"
                            : "Awaiting shelter"}
                          {doc ? " · manifest v" + doc.revision : ""}
                        </p>
                        <label>
                          {t(
                            "Tags you physically checked, separated by commas",
                            "जाँचे गए टैग, कॉमा से अलग करें",
                          )}
                          <input
                            value={report}
                            onChange={(e) => enter(e.target.value)}
                            placeholder="Type NONE if no jackets arrived"
                          />
                        </label>
                        <button
                          className="primary"
                          disabled={!report.trim()}
                          onClick={() =>
                            save("report", {
                              tags:
                                report.trim() === "NONE"
                                  ? []
                                  : report.split(",").map((x) => x.trim()),
                            })
                          }
                        >
                          {t("Submit independent report", "रिपोर्ट दें")}
                        </button>
                      </>
                    )}
                  </>
                )}
                {j.status === "DELIVERED" && (
                  <b>
                    {item} · Delivered · {r.point}
                  </b>
                )}
              </section>
            )}
            {item && (
              <details>
                <summary>Tag history · {item}</summary>
                {d.history?.[item]
                  ?.slice()
                  .reverse()
                  .map((x: Obj) => (
                    <p key={x.version}>
                      v{x.version} ·{" "}
                      {new Date(x.at * 1000).toLocaleTimeString()} · {x.role} ·{" "}
                      {x.action} · {x.old || "Hub"} → {x.new || "Hub"} ·{" "}
                      {x.status}
                    </p>
                  ))}
              </details>
            )}
            <details>
              <summary>Stock & shelter demand</summary>
              {points.map((point) => {
                const stock = jackets.filter(
                  (k) =>
                    d.j[k].point === point &&
                    ["AVAILABLE", "RESERVED", "PLANNED"].includes(
                      d.j[k].status,
                    ),
                );
                const demand = slots.filter((s) => d.r[s].point === point);
                return (
                  <p key={point}>
                    {point} · {stock.length} at hub (
                    {stock.filter((k) => d.j[k].status === "RESERVED").length}{" "}
                    reserved) · {demand.length} requests{" "}
                    {["XS", "S", "M", "L", "XL", "XXL"].map((size) => {
                      const n = demand.filter(
                        (s) => d.r[s].preferred === size,
                      ).length;
                      return n ? " · " + n + " " + size : "";
                    })}
                  </p>
                );
              })}
            </details>
          </>
        )}
      </fieldset>
    </dialog>
  );
}
