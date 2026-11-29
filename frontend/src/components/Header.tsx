import React, { useState } from "react";

import {
  CheckSquare,
  ClipboardList,
  LayoutDashboard,
  ListTodo,
  LogOut,
  Settings,
} from "lucide-react";
import { Link, NavLink, useNavigate } from "react-router-dom";

import { logout } from "../api/auth";
import ThemeToggle from "./ThemeToggle";

interface HeaderProps {
  username?: string;
  onLogout: () => void;
}

export const Header: React.FC<HeaderProps> = ({ username, onLogout }) => {
  const navigate = useNavigate();
  const [logoutError, setLogoutError] = useState("");

  const handleLogout = async () => {
    setLogoutError("");
    try {
      await logout();
    } catch {
      setLogoutError("Sign-out failed. Please retry.");
      return;
    }
    onLogout();
    navigate("/login");
  };

  return (
    <header className="app-header fade-in">
      <Link to="/dashboard" className="brand" style={{ cursor: "pointer", textDecoration: "none" }}>
        <CheckSquare size={28} style={{ color: "var(--accent-color)" }} />
        <span>TodoSphere</span>
      </Link>

      <nav aria-label="Main navigation" className="app-navigation">
        <NavLink
          to="/dashboard"
          className={({ isActive }) => `btn ${isActive ? "btn-primary" : "btn-secondary"}`}
        >
          <LayoutDashboard size={16} />
          <span>Dashboard</span>
        </NavLink>

        <NavLink
          to="/tasks"
          className={({ isActive }) => `btn ${isActive ? "btn-primary" : "btn-secondary"}`}
        >
          <ListTodo size={16} />
          <span>Tasks</span>
        </NavLink>

        <NavLink
          to="/audit"
          className={({ isActive }) => `btn ${isActive ? "btn-primary" : "btn-secondary"}`}
        >
          <ClipboardList size={16} />
          <span>Audits</span>
        </NavLink>
        <NavLink
          to="/settings"
          className={({ isActive }) => `btn ${isActive ? "btn-primary" : "btn-secondary"}`}
        >
          <Settings size={16} />
          <span>Settings</span>
        </NavLink>
      </nav>
      {logoutError && <span role="alert">{logoutError}</span>}

      <div className="header-actions">
        {username && (
          <span className="header-user">
            Hi, <strong>{username}</strong>
          </span>
        )}
        <ThemeToggle />
        <button
          type="button"
          onClick={handleLogout}
          className="btn btn-secondary"
          style={{
            padding: "0.5rem 1rem",
            fontSize: "0.875rem",
            display: "flex",
            alignItems: "center",
            gap: "0.25rem",
          }}
          aria-label="Logout"
        >
          <LogOut size={16} />
          <span>Logout</span>
        </button>
      </div>
    </header>
  );
};

export default Header;
