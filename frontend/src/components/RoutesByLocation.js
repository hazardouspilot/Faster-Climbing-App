import React, { useState, useEffect, useRef, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import AddAttemptModal from "./AddAttemptModal";
import styles from "../RoutesByLocation.module.css";
import { api } from "../api";

// ---------------------------------------------------------------------------
// Remembered selection: opens straight to your last gym / type / wall.
// First-ever visit defaults to Urban Climb Blackburn.
// ---------------------------------------------------------------------------
const SELECTION_KEY = "climbSelection";
const LAST_MODE_KEY = "lastMode";
const DEFAULT_SELECTION = { company: "Urban Climb", suburb: "Blackburn" };

function loadSelection() {
  try {
    return JSON.parse(localStorage.getItem(SELECTION_KEY)) || DEFAULT_SELECTION;
  } catch {
    return DEFAULT_SELECTION;
  }
}

function readLocal(key) {
  try {
    return localStorage.getItem(key) || "";
  } catch {
    return "";
  }
}

function writeLocal(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* storage unavailable (private mode) - not fatal */
  }
}

// Format date as D-MMM (e.g. 6-Jun, 15-Dec)
function formatDateShort(dateStr) {
  if (!dateStr) return "";
  const d = new Date(dateStr);
  if (isNaN(d)) return dateStr;
  return `${d.getDate()}-${d.toLocaleString("en-US", { month: "short" })}`;
}
// Format time as HH:MM
function formatTimeShort(timeStr) {
  if (!timeStr) return "";
  const match = timeStr.match(/(\d{1,2}):(\d{2})/);
  return match ? `${match[1]}:${match[2]}` : timeStr;
}
function formatDatetime(dateStr, timeStr) {
  if (!dateStr && !timeStr) return "";
  return `${formatDateShort(dateStr)} ${formatTimeShort(timeStr)}`.trim();
}

// Per-route summary of the user's attempts at this wall: count + whether sent.
function summariseAttempts(attempts) {
  const byRoute = {};
  attempts.forEach((a) => {
    const s = byRoute[a.RID] || { count: 0, sent: false };
    s.count += 1;
    if (a.Result === "Sent") s.sent = true;
    byRoute[a.RID] = s;
  });
  return byRoute;
}

const ProjectsDashboard = ({ company, suburb, climbType, refreshKey }) => {
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!(company && suburb && climbType)) {
      setProjects([]);
      return;
    }
    setLoading(true);
    api("attempts", { params: { dashboard: "projects", company, suburb, type_column: climbType } })
      .then((data) => setProjects(data.projects || []))
      .catch(() => setProjects([]))
      .finally(() => setLoading(false));
  }, [company, suburb, climbType, refreshKey]);

  if (!(company && suburb && climbType)) {
    return (
      <div style={{ margin: 24 }}>
        <h3>Projects</h3>
        <div>Select a Company, Gym and Climb Type to see your Projects</div>
      </div>
    );
  }
  return (
    <div className={styles.dashboardContainer}>
      <h3>Projects</h3>
      {loading ? (
        <div>Loading...</div>
      ) : projects.length === 0 ? (
        <div>No projects found.</div>
      ) : (
        <table className={styles.styledTable}>
          <thead>
            <tr>
              <th>Gr</th>
              <th>Colour</th>
              <th>Loc</th>
              <th>Mode</th>
              <th>Att</th>
              <th>Last</th>
              <th>Best</th>
            </tr>
          </thead>
          <tbody>
            {projects.map((p, idx) => (
              <tr key={idx}>
                <td>{p.Grade}</td>
                <td>{p.Colour}</td>
                <td>{p.Location}</td>
                <td>{p.Mode_column}</td>
                <td>{p.Attempts}</td>
                <td>{formatDateShort(p.LastAttempt)}</td>
                <td>{p.BestResult}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
};

// Stays open after "Add + next" so a freshly reset wall can be entered quickly.
function AddRouteModal({ open, onClose, onSubmit, grades, colors, loading, error, climbType, location }) {
  const [grade, setGrade] = useState("");
  const [color, setColor] = useState("");
  const [numberHolds, setNumberHolds] = useState("");
  const [addedCount, setAddedCount] = useState(0);
  const initialFocus = useRef(null);

  useEffect(() => {
    if (open) {
      setGrade("");
      setColor("");
      setNumberHolds("");
      setAddedCount(0);
      if (initialFocus.current) initialFocus.current.focus();
    }
  }, [open]);

  if (!open) return null;

  const submit = async (keepOpen) => {
    if (!grade || !color) return;
    const ok = await onSubmit({ grade, color, numberHolds }, keepOpen);
    if (ok && keepOpen) {
      setAddedCount((n) => n + 1);
      setGrade("");
      setColor("");
      setNumberHolds("");
      if (initialFocus.current) initialFocus.current.focus();
    }
  };

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,0.4)",
        zIndex: 1000,
        overflowY: "auto",
      }}
    >
      <div
        style={{
          background: "#fff",
          width: "min(420px, 94vw)",
          margin: "6vh auto",
          padding: 20,
          borderRadius: 8,
          boxShadow: "0 2px 12px #0002",
        }}
      >
        <h3>Add route{location ? ` to wall ${location}` : ""}</h3>
        {addedCount > 0 && (
          <div style={{ color: "#1e8449", marginBottom: 8 }}>{addedCount} added. Next one:</div>
        )}
        {error && <div style={{ color: "red", marginBottom: 8 }}>{error}</div>}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submit(false);
          }}
        >
          <div style={{ marginBottom: 12 }}>
            <label>
              Grade
              <select ref={initialFocus} value={grade} onChange={(e) => setGrade(e.target.value)} required style={{ width: "100%" }}>
                <option value="">Select Grade</option>
                {grades.map((g) => (
                  <option key={g.Grade} value={g.Grade}>
                    {g.Grade}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div style={{ marginBottom: 12 }}>
            <label>
              Colour
              <select value={color} onChange={(e) => setColor(e.target.value)} required style={{ width: "100%" }}>
                <option value="">Select Colour</option>
                {colors.map((c) => (
                  <option key={c.Colour} value={c.Colour}>
                    {c.Colour}
                  </option>
                ))}
              </select>
            </label>
          </div>
          {climbType === "Boulder" && (
            <div style={{ marginBottom: 12 }}>
              <label>
                Number of holds (optional)
                <input type="number" min="0" value={numberHolds} onChange={(e) => setNumberHolds(e.target.value)} />
              </label>
            </div>
          )}
          <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, flexWrap: "wrap" }}>
            <button type="button" onClick={onClose} style={{ background: "#95a5a6" }}>
              Done
            </button>
            <button type="button" disabled={loading} onClick={() => submit(true)}>
              {loading ? "Adding..." : "Add + next"}
            </button>
            <button type="submit" disabled={loading}>
              {loading ? "Adding..." : "Add & close"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function RoutesByLocation({ username }) {
  const navigate = useNavigate();
  const restoreRef = useRef(loadSelection()); // pending selection to restore, cleared once applied

  const [company, setCompany] = useState("");
  const [suburb, setSuburb] = useState("");
  const [climbType, setClimbType] = useState("");
  const [climbTypes, setClimbTypes] = useState([]);
  const [location, setLocation] = useState("");
  const [locations, setLocations] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [companies, setCompanies] = useState([]);
  const [gyms, setGyms] = useState([]);
  const [refreshKey, setRefreshKey] = useState(0);
  const refresh = () => setRefreshKey((k) => k + 1);

  const [attemptModalOpen, setAttemptModalOpen] = useState(false);
  const [selectedRoute, setSelectedRoute] = useState(null);
  const [attemptSaving, setAttemptSaving] = useState(false);
  const [attemptError, setAttemptError] = useState("");
  const [lastMode, setLastMode] = useState(() => readLocal(LAST_MODE_KEY));

  const [userAttempts, setUserAttempts] = useState([]);
  const [sortedAttempts, setSortedAttempts] = useState([]);
  const [sortBy, setSortBy] = useState("Grade");
  const [sortDirection, setSortDirection] = useState("desc");

  const [addRouteOpen, setAddRouteOpen] = useState(false);
  const [grades, setGrades] = useState([]);
  const [colors, setColors] = useState([]);
  const [addRouteLoading, setAddRouteLoading] = useState(false);
  const [addRouteError, setAddRouteError] = useState("");

  const flash = (message) => {
    setNotice(message);
    setTimeout(() => setNotice(""), 4000);
  };

  // Remember the current selection (but not while a restore is still in progress)
  useEffect(() => {
    if (restoreRef.current || !company) return;
    writeLocal(SELECTION_KEY, JSON.stringify({ company, suburb, climbType, location }));
  }, [company, suburb, climbType, location]);

  // Companies on mount
  useEffect(() => {
    api("misc_additions", { params: { entity: "company" } })
      .then((data) => {
        const names = data.results.map((r) => r.CompanyName);
        setCompanies(names);
        const pending = restoreRef.current;
        if (pending && names.includes(pending.company)) setCompany(pending.company);
        else restoreRef.current = null;
      })
      .catch(() => {
        setCompanies([]);
        restoreRef.current = null;
      });
  }, []);

  // Gyms when company changes
  useEffect(() => {
    setSuburb("");
    setGyms([]);
    setClimbType("");
    setClimbTypes([]);
    setLocation("");
    setLocations([]);
    if (!company) return;
    api("misc_additions", { params: { entity: "gym", company } })
      .then((data) => {
        const suburbs = data.results.map((r) => r.Suburb);
        setGyms(suburbs);
        const pending = restoreRef.current;
        if (pending && pending.company === company && suburbs.includes(pending.suburb)) setSuburb(pending.suburb);
        else restoreRef.current = null;
      })
      .catch(() => {
        setGyms([]);
        restoreRef.current = null;
      });
  }, [company]);

  // Climb types + locations when gym changes
  useEffect(() => {
    setClimbType("");
    setClimbTypes([]);
    setLocation("");
    setLocations([]);
    if (!(company && suburb)) return;
    api("misc_additions", { params: { entity: "climbtype_location", company, suburb } })
      .then((data) => {
        const types = data.climbtypes.map((t) => t.ClimbType);
        const locs = data.locations.map((l) => ({ name: l.Location, climbType: l.ClimbType }));
        setClimbTypes(types);
        setLocations(locs);

        const pending = restoreRef.current;
        restoreRef.current = null;
        if (pending && pending.suburb === suburb && types.includes(pending.climbType)) {
          setClimbType(pending.climbType);
          if (locs.some((l) => l.name === pending.location && l.climbType === pending.climbType)) {
            setLocation(pending.location);
          }
        } else if (types.length === 1) {
          setClimbType(types[0]);
        }
      })
      .catch(() => {
        setClimbTypes([]);
        setLocations([]);
        restoreRef.current = null;
      });
  }, [company, suburb]);

  // Routes at the selected wall (auto-loads; no "Fetch" button needed)
  const fetchRoutes = useCallback(async () => {
    if (!(company && suburb && climbType && location)) {
      setRoutes([]);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const data = await api("routes", { params: { company, suburb, location, type_column: climbType } });
      setRoutes(data.routes || []);
    } catch (e) {
      setError(e.message);
      setRoutes([]);
    } finally {
      setLoading(false);
    }
  }, [company, suburb, climbType, location]);

  useEffect(() => {
    fetchRoutes();
  }, [fetchRoutes, refreshKey]);

  // My attempts at this wall
  useEffect(() => {
    if (!(company && suburb && location && climbType)) {
      setUserAttempts([]);
      return;
    }
    api("attempts", { params: { company, suburb, location, type_column: climbType } })
      .then((data) => setUserAttempts(data.attempts || []))
      .catch(() => setUserAttempts([]));
  }, [company, suburb, location, climbType, refreshKey]);

  // All my attempts at this gym, by difficulty
  useEffect(() => {
    if (!(company && suburb && climbType)) {
      setSortedAttempts([]);
      return;
    }
    api("attempts", { params: { dashboard: "all_attempts_sorted", company, suburb, type_column: climbType } })
      .then((data) => setSortedAttempts(data.sorted_attempts || []))
      .catch(() => setSortedAttempts([]));
  }, [company, suburb, climbType, refreshKey]);

  // Grades/colours for the add-route form
  useEffect(() => {
    if (!(addRouteOpen && company && suburb && climbType)) return;
    setAddRouteError("");
    api("misc_additions", { params: { entity: "grades", company, suburb, climbType } })
      .then((data) => setGrades((data.results || []).sort((a, b) => a.GradeOrder - b.GradeOrder)))
      .catch(() => setGrades([]));
    api("misc_additions", { params: { entity: "colours", company } })
      .then((data) => setColors(data.results || []))
      .catch(() => setColors([]));
  }, [addRouteOpen, company, suburb, climbType]);

  // Locations for the chosen type, numeric order where possible
  let filteredLocations = climbType ? locations.filter((l) => l.climbType === climbType) : locations;
  if (filteredLocations.length > 0 && filteredLocations.every((l) => /^\d+$/.test(l.name))) {
    filteredLocations = [...filteredLocations].sort((a, b) => Number(a.name) - Number(b.name));
  }

  const routeSummary = summariseAttempts(userAttempts);

  function handleSort(column) {
    if (sortBy === column) setSortDirection(sortDirection === "asc" ? "desc" : "asc");
    else {
      setSortBy(column);
      setSortDirection("asc");
    }
  }
  function renderSortIcon(column) {
    if (sortBy !== column) return null;
    return sortDirection === "asc" ? "▲" : "▼";
  }
  function getSortedAttempts() {
    return [...sortedAttempts].sort((a, b) => {
      let valA;
      let valB;
      switch (sortBy) {
        case "Grade":
          valA = a.GradeOrder ?? a.Grade;
          valB = b.GradeOrder ?? b.Grade;
          break;
        case "Location": {
          const numeric = /^\d+$/.test(a.Location || "") && /^\d+$/.test(b.Location || "");
          valA = numeric ? Number(a.Location) : a.Location || "";
          valB = numeric ? Number(b.Location) : b.Location || "";
          break;
        }
        case "Mode_column":
          valA = a.Mode_column || "";
          valB = b.Mode_column || "";
          break;
        case "Result":
          valA = a.ResultOrder ?? 0;
          valB = b.ResultOrder ?? 0;
          break;
        case "Datetime":
          valA = new Date(`${a.Date_column}T${a.Time_column || "00:00"}`);
          valB = new Date(`${b.Date_column}T${b.Time_column || "00:00"}`);
          break;
        default:
          valA = a[sortBy] || "";
          valB = b[sortBy] || "";
      }
      if (valA < valB) return sortDirection === "asc" ? -1 : 1;
      if (valA > valB) return sortDirection === "asc" ? 1 : -1;
      return 0;
    });
  }

  const archiveRoute = async (route) => {
    if (!window.confirm(`Archive ${route.Grade} ${route.Colour}? (Your attempts are kept.)`)) return;
    setError("");
    try {
      await api("routes", { method: "POST", body: { action: "archive", rid: route.RID } });
      flash("Route archived");
      refresh();
    } catch (e) {
      setError(e.message);
    }
  };

  const resetWall = async () => {
    const n = routes.length;
    if (
      !window.confirm(
        `Wall reset: archive all ${n} current route${n === 1 ? "" : "s"} on wall ${location}?\n\n` +
          "Your attempt history is kept. Then add the new routes."
      )
    )
      return;
    setError("");
    try {
      const data = await api("routes", {
        method: "POST",
        body: { action: "archive_location", company, suburb, location, type_column: climbType },
      });
      flash(`${data.archived} route(s) archived. Add the new set:`);
      refresh();
      setAddRouteOpen(true);
    } catch (e) {
      setError(e.message);
    }
  };

  const openAttempt = (route) => {
    setSelectedRoute({ ...route, Location: location });
    setAttemptError("");
    setAttemptModalOpen(true);
  };

  const handleAttemptSubmit = async (attemptData) => {
    setAttemptSaving(true);
    setAttemptError("");
    try {
      const data = await api("attempts", { method: "POST", body: attemptData });
      writeLocal(LAST_MODE_KEY, attemptData.mode);
      setLastMode(attemptData.mode);
      setAttemptModalOpen(false);
      setSelectedRoute(null);
      flash(`Logged attempt #${data.attempt_no}: ${attemptData.result}`);
      refresh();
    } catch (e) {
      setAttemptError(e.message);
    } finally {
      setAttemptSaving(false);
    }
  };

  // Returns true on success so the modal can stay open for "Add + next"
  const handleAddRoute = async ({ grade, color, numberHolds }, keepOpen) => {
    setAddRouteLoading(true);
    setAddRouteError("");
    try {
      await api("routes", {
        method: "POST",
        body: {
          action: "add",
          routes: [
            {
              companyName: company,
              suburb,
              location,
              type_column: climbType,
              grade,
              colour: color,
              numberHolds: climbType === "Boulder" && numberHolds !== "" ? Number(numberHolds) : undefined,
            },
          ],
        },
      });
      if (!keepOpen) setAddRouteOpen(false);
      refresh();
      return true;
    } catch (e) {
      setAddRouteError(e.message);
      return false;
    } finally {
      setAddRouteLoading(false);
    }
  };

  const wallSelected = company && suburb && climbType && location;

  return (
    <div className={styles.dashboardContainer}>
      <ProjectsDashboard company={company} suburb={suburb} climbType={climbType} refreshKey={refreshKey} />

      <h3 style={{ marginTop: 16 }}>Log attempts</h3>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 12 }}>
        <select value={company} onChange={(e) => setCompany(e.target.value)}>
          <option value="">Company</option>
          {companies.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <select value={suburb} onChange={(e) => setSuburb(e.target.value)} disabled={!company}>
          <option value="">Gym</option>
          {gyms.map((g) => (
            <option key={g} value={g}>
              {g}
            </option>
          ))}
        </select>
        <select
          value={climbType}
          onChange={(e) => {
            setClimbType(e.target.value);
            setLocation("");
          }}
          disabled={!suburb || climbTypes.length === 0}
        >
          <option value="">Type</option>
          {climbTypes.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
        <select
          value={location}
          onChange={(e) => setLocation(e.target.value)}
          disabled={!climbType}
          style={{ fontWeight: 600 }}
        >
          <option value="">Wall</option>
          {filteredLocations.map((l) => (
            <option key={l.name} value={l.name}>
              {l.name}
            </option>
          ))}
        </select>
      </div>

      {notice && (
        <div role="status" style={{ background: "#e8f8ef", color: "#1e8449", padding: "8px 12px", borderRadius: 6, marginBottom: 8 }}>
          {notice}
        </div>
      )}
      {error && <div style={{ color: "red", marginBottom: 8 }}>{error}</div>}
      {loading && <div>Loading routes…</div>}

      {wallSelected && !loading && (
        <>
          {routes.length === 0 ? (
            <div style={{ margin: "8px 0" }}>No current routes on this wall yet.</div>
          ) : (
            <table className={styles.styledTable}>
              <thead>
                <tr>
                  <th>Grade</th>
                  <th>Colour</th>
                  {climbType === "Boulder" && <th>Holds</th>}
                  <th>Me</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {routes.map((route) => {
                  const s = routeSummary[route.RID];
                  return (
                    <tr key={route.RID}>
                      <td>{route.Grade}</td>
                      <td>{route.Colour}</td>
                      {climbType === "Boulder" && <td>{route.NumberHolds || ""}</td>}
                      <td>{s ? (s.sent ? "✓ sent" : `${s.count} att`) : "–"}</td>
                      <td style={{ whiteSpace: "nowrap" }}>
                        <button onClick={() => openAttempt(route)} style={{ padding: "8px 14px" }}>
                          Log
                        </button>{" "}
                        <button
                          onClick={() => archiveRoute(route)}
                          title="Archive route"
                          style={{ background: "transparent", color: "#888", padding: "8px 6px" }}
                        >
                          ✕
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", margin: "12px 0" }}>
            <button onClick={() => setAddRouteOpen(true)}>+ Add routes</button>
            {routes.length > 0 && (
              <button onClick={resetWall} style={{ background: "#e67e22" }}>
                Wall reset
              </button>
            )}
            <button onClick={refresh} style={{ background: "#95a5a6" }}>
              Refresh
            </button>
          </div>
        </>
      )}

      <div className={styles.dashboardContainer}>
        <h3>Your attempts on this wall</h3>
        {userAttempts.length === 0 ? (
          <div>No attempts found.</div>
        ) : (
          <table className={styles.styledTable}>
            <thead>
              <tr>
                <th>Gr</th>
                <th>Colour</th>
                <th>Mode</th>
                <th>Result</th>
                <th>Notes</th>
                <th>When</th>
              </tr>
            </thead>
            <tbody>
              {userAttempts.map((a, idx) => (
                <tr key={idx}>
                  <td>{a.Grade}</td>
                  <td>{a.Colour}</td>
                  <td>{a.Mode_column}</td>
                  <td>{a.Result}</td>
                  <td>{a.Notes}</td>
                  <td>{formatDatetime(a.Date_column, a.Time_column)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {sortedAttempts.length > 0 && (
        <div className={styles.dashboardContainer}>
          <h3>All attempts by difficulty</h3>
          <table className={styles.styledTable}>
            <thead>
              <tr>
                <th onClick={() => handleSort("Grade")} style={{ cursor: "pointer" }}>
                  Grade {renderSortIcon("Grade")}
                </th>
                <th>Colour</th>
                <th onClick={() => handleSort("Location")} style={{ cursor: "pointer" }}>
                  Wall {renderSortIcon("Location")}
                </th>
                <th onClick={() => handleSort("Mode_column")} style={{ cursor: "pointer" }}>
                  Mode {renderSortIcon("Mode_column")}
                </th>
                <th onClick={() => handleSort("Result")} style={{ cursor: "pointer" }}>
                  Result {renderSortIcon("Result")}
                </th>
                <th>Notes</th>
                <th onClick={() => handleSort("Datetime")} style={{ cursor: "pointer" }}>
                  When {renderSortIcon("Datetime")}
                </th>
              </tr>
            </thead>
            <tbody>
              {getSortedAttempts().map((a, idx) => (
                <tr key={idx}>
                  <td>{a.Grade}</td>
                  <td>{a.Colour}</td>
                  <td>{a.Location}</td>
                  <td>{a.Mode_column}</td>
                  <td>{a.Result}</td>
                  <td>{a.Notes}</td>
                  <td>{formatDatetime(a.Date_column, a.Time_column)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div style={{ marginTop: 32 }}>
        <button onClick={() => navigate("/add-gyms")} style={{ background: "#95a5a6" }}>
          Add gym / wall / colour details
        </button>
      </div>

      <AddAttemptModal
        open={attemptModalOpen}
        onClose={() => setAttemptModalOpen(false)}
        onSubmit={handleAttemptSubmit}
        route={selectedRoute || {}}
        saving={attemptSaving}
        error={attemptError}
        defaultMode={lastMode}
      />
      <AddRouteModal
        open={addRouteOpen}
        onClose={() => setAddRouteOpen(false)}
        onSubmit={handleAddRoute}
        grades={grades}
        colors={colors}
        loading={addRouteLoading}
        error={addRouteError}
        climbType={climbType}
        location={location}
      />
    </div>
  );
}

export default RoutesByLocation;
