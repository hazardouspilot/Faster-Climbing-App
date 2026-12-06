import React, { useState, useEffect } from "react";
import { api } from "../api";

// Reference lists rarely change: fetch once per page load.
let cachedResults = null;
let cachedModes = null;

function nowDate() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
function nowTime() {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

const chip = (selected) => ({
  padding: "10px 8px",
  borderRadius: 8,
  border: selected ? "2px solid #1f6fb2" : "1px solid #ccd",
  background: selected ? "#3498db" : "#fff",
  color: selected ? "#fff" : "#333",
  fontSize: "0.95rem",
  fontWeight: selected ? 600 : 400,
});

// Fast path at the wall: tap a result, (mode is remembered), tap Save.
// Everything else is optional and tucked under "More details".
const AddAttemptModal = ({ open, onClose, onSubmit, route, saving, error, defaultMode }) => {
  const [resultOptions, setResultOptions] = useState(cachedResults || []);
  const [modeOptions, setModeOptions] = useState(cachedModes || []);
  const [result, setResult] = useState("");
  const [mode, setMode] = useState("");
  const [notes, setNotes] = useState("");
  const [rating, setRating] = useState(0);
  const [attemptNo, setAttemptNo] = useState("");
  const [video, setVideo] = useState("");
  const [date, setDate] = useState(nowDate());
  const [time, setTime] = useState(nowTime());

  useEffect(() => {
    if (!open) return;
    setResult("");
    setNotes("");
    setRating(0);
    setAttemptNo("");
    setVideo("");
    setDate(nowDate());
    setTime(nowTime());
    setMode(defaultMode || "");

    if (!cachedResults) {
      api("misc_additions", { params: { entity: "result" } })
        .then((data) => {
          cachedResults = data.results.map((r) => r.Result);
          setResultOptions(cachedResults);
        })
        .catch(() => setResultOptions([]));
    }
    if (!cachedModes) {
      api("misc_additions", { params: { entity: "mode" } })
        .then((data) => {
          cachedModes = data.results.map((r) => r.Mode_column);
          setModeOptions(cachedModes);
          if (!defaultMode && cachedModes.length === 1) setMode(cachedModes[0]);
        })
        .catch(() => setModeOptions([]));
    }
  }, [open, defaultMode]);

  if (!open) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!result || !mode) return;
    onSubmit({
      rid: route.RID,
      mode,
      result,
      rating,
      notes,
      attemptNo: attemptNo === "" ? null : Number(attemptNo), // blank = automatic
      video,
      date,
      time,
    });
  };

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,0.5)",
        display: "flex",
        alignItems: "flex-start",
        justifyContent: "center",
        zIndex: 1000,
        overflowY: "auto",
      }}
    >
      <div
        style={{
          background: "#fff",
          padding: 16,
          borderRadius: 10,
          width: "min(460px, 94vw)",
          margin: "4vh 0",
        }}
      >
        <h3 style={{ marginBottom: 8 }}>
          {route.Grade} · {route.Colour}
          {route.Location ? ` · wall ${route.Location}` : ""}
        </h3>
        {error && <div className="error-message" style={{ color: "#c0392b", marginBottom: 8 }}>{error}</div>}
        <form onSubmit={handleSubmit}>
          <div style={{ fontWeight: 600, marginBottom: 6 }}>Result</div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 6, marginBottom: 12 }}>
            {resultOptions.length === 0 && <div>Loading…</div>}
            {resultOptions.map((opt) => (
              <button type="button" key={opt} onClick={() => setResult(opt)} style={chip(result === opt)}>
                {opt}
              </button>
            ))}
          </div>

          <div style={{ fontWeight: 600, marginBottom: 6 }}>Mode</div>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 12 }}>
            {modeOptions.map((opt) => (
              <button type="button" key={opt} onClick={() => setMode(opt)} style={{ ...chip(mode === opt), flex: 1 }}>
                {opt}
              </button>
            ))}
          </div>

          <textarea
            placeholder="Notes (optional)"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            rows={2}
            style={{ width: "100%", padding: 8, borderRadius: 6, border: "1px solid #ccd", marginBottom: 8 }}
          />

          <details style={{ marginBottom: 12 }}>
            <summary style={{ cursor: "pointer", color: "#1f6fb2" }}>More details</summary>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginTop: 8 }}>
              <label>
                Attempt no.
                <input
                  type="number"
                  min="1"
                  placeholder="auto"
                  value={attemptNo}
                  onChange={(e) => setAttemptNo(e.target.value)}
                />
              </label>
              <label>
                Rating (0–5)
                <input
                  type="number"
                  min="0"
                  max="5"
                  value={rating}
                  onChange={(e) => setRating(Number(e.target.value))}
                />
              </label>
              <label>
                Date
                <input type="date" value={date} onChange={(e) => setDate(e.target.value)} />
              </label>
              <label>
                Time
                <input type="time" value={time} onChange={(e) => setTime(e.target.value)} />
              </label>
              <label style={{ gridColumn: "1 / -1" }}>
                Video URL
                <input type="text" value={video} onChange={(e) => setVideo(e.target.value)} />
              </label>
            </div>
          </details>

          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="submit"
              disabled={!result || !mode || saving}
              style={{ flex: 2, padding: "12px", fontSize: "1.05rem", opacity: !result || !mode ? 0.6 : 1 }}
            >
              {saving ? "Saving…" : "Save attempt"}
            </button>
            <button
              type="button"
              onClick={onClose}
              style={{ flex: 1, background: "#95a5a6", padding: "12px" }}
            >
              Cancel
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default AddAttemptModal;
