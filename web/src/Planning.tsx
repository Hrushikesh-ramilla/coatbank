import { useEffect, useRef, useState } from "react";
import { ArrowRight, Check, Copy, X } from "lucide-react";

type Move = { tag: string; size: string; slot: string; prior: string | null };
type Offer = {
  size: string;
  gain: number;
  changed: number;
  moves: Move[];
  urgency: Record<string, number>;
  covered: string[];
  waiting: string[];
};
type Advice = {
  before: Offer[];
  after: Offer[] | null;
  point: string;
  version: number;
  message: string | null;
  message_hi: string | null;
};

export function Sheet({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      className="panel sheet"
      ref={ref}
      aria-label={title}
      onCancel={close}
    >
      <div className="line spread">
        <h2>{title}</h2>
        <button aria-label="Close" onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}

export function Chain({ moves }: { moves: Move[] }) {
  return (
    <div className="chain">
      {moves.map((m, i) => (
        <div key={m.tag} style={{ animationDelay: i * 0.65 + "s" }}>
          <b>{m.size}</b>
          <span>{m.tag === "~offer" ? "New offer" : m.tag}</span>
          <ArrowRight />
          <strong>Request {m.slot}</strong>
          <small>{m.prior ? "from " + m.prior : ""}</small>
        </div>
      ))}
    </div>
  );
}

function Choices({ label, rows }: { label: string; rows: Offer[] }) {
  const useful = rows.filter((x) => x.gain > 0);
  return (
    <div>
      <small>{label}</small>
      <div className="line">
        {useful.map((x) => (
          <b key={x.size}>{x.size}</b>
        ))}
        {!useful.length && "None"}
      </div>
    </div>
  );
}

export function AdviceSheet({
  pickup,
  load,
  close,
  check,
  preview,
}: {
  pickup?: { tag: string; slot: string; size: string };
  load: () => Promise<Advice>;
  close: () => void;
  check: () => Promise<boolean>;
  preview: (size: string) => void;
}) {
  const [data, set] = useState<Advice>(),
    [error, fail] = useState(""),
    [hindi, translate] = useState(false),
    [copied, mark] = useState(false),
    [all, expand] = useState(false),
    [open, select] = useState("");
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    load()
      .then((x) => {
        if (alive.current) set(x);
      })
      .catch((e) => {
        if (alive.current) fail(e.message);
      });
    return () => {
      alive.current = false;
    };
  }, []);
  async function copy() {
    try {
      if (!(await check()))
        throw Error(
          "The drive changed. Close this preview and refresh the list.",
        );
      if (!alive.current) return;
      await navigator.clipboard.writeText(
        hindi ? data!.message_hi! : data!.message!,
      );
      mark(true);
    } catch (e: any) {
      fail(e.message || "Clipboard unavailable.");
    }
  }
  const row = data?.before.find((x) => x.size === open);
  return (
    <Sheet
      title={pickup ? "What changes after pickup?" : "Which sizes would help?"}
      close={close}
    >
      {error ? (
        <p role="alert" className="notice bad">
          {error}
        </p>
      ) : !data ? (
        <p>Checking six separate offers…</p>
      ) : (
        <>
          <div className="eyebrow">
            {data.point} · Saved v{data.version}
          </div>
          {pickup && data.after ? (
            <div className="stack">
              <p>
                Preview only · {pickup.tag} · {pickup.size} leaves with a
                volunteer for {pickup.slot}.
              </p>
              <div className="beforeAfter">
                <Choices label="Helpful now" rows={data.before} />
                <ArrowRight />
                <Choices label="Helpful after pickup" rows={data.after} />
              </div>
              <p>
                Each size shown adds one match on its own. Once a jacket leaves,
                its destination is protected.
              </p>
              <button className="outline" onClick={close}>
                Close without claiming
              </button>
            </div>
          ) : (
            <>
              <p>
                {data.message
                  ? "One jacket, alternative sizes. Each offer starts from the same plan."
                  : "No single size adds another match here."}
              </p>
              <div className="offers">
                {data.before
                  .filter(
                    (o) =>
                      all ||
                      !data.message ||
                      o.gain > 0 ||
                      o.urgency.Critical > 0 ||
                      o.urgency.High > 0,
                  )
                  .map((o) => (
                    <div className="offer" key={o.size}>
                      <b>{o.size}</b>
                      <strong>
                        {o.gain
                          ? "+1 match"
                          : o.urgency.Critical > 0
                            ? "+1 critical, same total"
                            : o.urgency.High > 0
                              ? "+1 high, same total"
                              : "No gain"}
                      </strong>
                      <span>
                        {o.changed} {o.changed === 1 ? "change" : "changes"}
                      </span>
                      <button
                        disabled={!o.moves.length}
                        aria-expanded={open === o.size}
                        aria-label={"See moves for " + o.size}
                        onClick={() => select(open === o.size ? "" : o.size)}
                      >
                        {o.moves.length ? "See moves" : "—"}
                      </button>
                    </div>
                  ))}
              </div>
              {data.message && (
                <button className="minor" onClick={() => expand(!all)}>
                  {all ? "Show useful offers" : "Show all six sizes"}
                </button>
              )}
              {row ? (
                <div key={row.size}>
                  <Chain moves={row.moves} />
                  {row.waiting.length > 0 && (
                    <p>Now waiting · {row.waiting.join(", ")}</p>
                  )}
                  <button className="primary" onClick={() => preview(row.size)}>
                    Preview {row.size} donation <ArrowRight />
                  </button>
                </div>
              ) : (
                data.message && (
                  <div className="appeal">
                    <div>
                      <p lang={hindi ? "hi" : "en"}>
                        {hindi ? data.message_hi : data.message}
                      </p>
                      <button
                        className="minor"
                        onClick={() => {
                          translate(!hindi);
                          mark(false);
                        }}
                      >
                        {hindi ? "English" : "हिंदी"}
                      </button>
                    </div>
                    <button className="claim" onClick={copy}>
                      {copied ? (
                        <>
                          <Check />
                          Copied
                        </>
                      ) : (
                        <>
                          <Copy />
                          Copy request
                        </>
                      )}
                    </button>
                  </div>
                )
              )}
            </>
          )}
        </>
      )}
    </Sheet>
  );
}
