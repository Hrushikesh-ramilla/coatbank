import { useState } from "react";
import { Sheet } from "./Planning";
import cost from "./tradeoffs.json";
import study from "./study.json";

export function Comparison({ close }: { close: () => void }) {
  const [summary, set] = useState(false);
  const { orders, small, large } = study;
  const names = [
    "Direct · urgency, fit",
    "Direct · fewest sizes first",
    "Final offer · no changes",
    "Final offer · one change allowed",
  ];
  return (
    <Sheet title="Does rearranging help?" close={close}>
      <div className="line benchTabs">
        <button aria-pressed={!summary} onClick={() => set(false)}>
          Six arrival orders
        </button>
        <button aria-pressed={summary} onClick={() => set(true)}>
          Synthetic drives
        </button>
      </div>
      {!summary ? (
        <div className="six">
          <p>Three requests · Same jackets in every order</p>
          <table>
            <thead>
              <tr>
                <th>Arrival</th>
                <th>Direct</th>
                <th>CoatBank</th>
              </tr>
            </thead>
            <tbody>
              {orders.map((x) => (
                <tr key={x.order}>
                  <th>{x.order.split("").join(" → ")}</th>
                  {[x.direct, x.app].map((v, i) => (
                    <td key={i}>
                      <span aria-hidden="true">
                        {orders[0].order.split("").map((_, k) => (
                          <i className={k < v ? "on" : ""} key={k} />
                        ))}
                      </span>
                      {v}/3
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="studyNote">
            Direct keeps earlier pairs and chooses by priority, fit and ID.
          </p>
        </div>
      ) : (
        <div className="study">
          <p>CoatBank matches more, the same or fewer requests.</p>
          {[small, large].map((group, i) => (
            <div key={i}>
              <h3>
                {group.drives.toLocaleString("en-US")} drives · {i ? 25 : 3}{" "}
                jackets and {i ? 25 : 3} requests each
              </h3>
              <table>
                <thead>
                  <tr>
                    <th>Compared with</th>
                    <th>Wins</th>
                    <th>Ties</th>
                    <th>Losses</th>
                  </tr>
                </thead>
                <tbody>
                  {group.rows.map((r, n) => (
                    <tr key={n}>
                      <th>{names[n]}</th>
                      <td>{r.wins}</td>
                      <td>{r.ties.toLocaleString("en-US")}</td>
                      <td>{r.losses}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
          <p className="studyNote">
            100 drives vs. urgency and fit · {large.rows[0].extra} extra matches
            · {cost.large.removed} prior pairs removed across all arrivals.
          </p>
        </div>
      )}
    </Sheet>
  );
}
