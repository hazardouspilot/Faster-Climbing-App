import React, { useState, useEffect } from "react";
import "./App.css";
import Login from "./components/Login";
import Register from "./components/Register";
import RoutesByLocation from "./components/RoutesByLocation";
import AddGyms from "./components/AddGyms";
import { Routes, Route } from "react-router-dom";
import { clearSession, getSession, onApiEvent, warmUp } from "./api";

function App() {
  const [user, setUser] = useState(() => getSession());
  const [showRegister, setShowRegister] = useState(false);
  const [waking, setWaking] = useState(false);

  useEffect(() => {
    warmUp();
    return onApiEvent((event) => {
      if (event.type === "waking") setWaking(event.active);
      if (event.type === "unauthorized") {
        clearSession();
        setUser(null);
      }
    });
  }, []);

  const handleLoginSuccess = (session) => {
    setUser(session);
    setShowRegister(false);
  };

  const handleLogout = () => {
    clearSession();
    setUser(null);
  };

  return (
    <div className="app-container">
      <header>
        <h1>My Climbing Logbook</h1>
        {user && (
          <div className="user-info">
            Welcome, {user.firstName || user.username}!
            <button onClick={handleLogout}>Logout</button>
          </div>
        )}
      </header>
      {waking && (
        <div className="waking-banner" role="status">
          Waking up the database (it naps when nobody's climbing)… this can take up to a minute.
        </div>
      )}
      <main>
        {!user ? (
          <div className="auth-container">
            {showRegister ? (
              <>
                <Register />
                <p>
                  Already have an account?{" "}
                  <button onClick={() => setShowRegister(false)}>Login instead</button>
                </p>
              </>
            ) : (
              <>
                <Login onLoginSuccess={handleLoginSuccess} />
                <p>
                  Don't have an account?{" "}
                  <button onClick={() => setShowRegister(true)}>Register instead</button>
                </p>
              </>
            )}
          </div>
        ) : (
          <div className="dashboard">
            <Routes>
              <Route path="/" element={<RoutesByLocation username={user.username} />} />
              <Route path="/add-gyms" element={<AddGyms username={user.username} />} />
            </Routes>
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
