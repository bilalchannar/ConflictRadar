import { Icon } from "./Icon.jsx";

const navigation = [
  { id: "dashboard", path: "/", label: "Dashboard", icon: "overview" },
  { id: "history", path: "/history", label: "Results & history", icon: "history" },
  { id: "performance", path: "/model-performance", label: "Model & performance", icon: "activity" },
];

export function Sidebar({ activeSection, collapsed, onNavigate, onToggle }) {
  return (
    <aside className={`sidebar${collapsed ? " is-collapsed" : ""}`}>
      <button
        aria-expanded={!collapsed}
        aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        className="brand"
        onClick={() => {
          onNavigate("dashboard");
          onToggle();
        }}
        title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        type="button"
      >
        <span className="brand-mark">
          <Icon name="radar" size={21} />
        </span>
        <span>ConflictRadar</span>
      </button>
      <p className="brand-subtitle">Merge intelligence workspace</p>

      <p className="sidebar-caption">Workspace</p>
      <nav aria-label="Main navigation" className="side-nav">
        {navigation.map((item) => (
          <a
            aria-current={activeSection === item.id ? "page" : undefined}
            className={activeSection === item.id ? "active" : ""}
            href={item.path}
            key={item.id}
            onClick={(event) => {
              event.preventDefault();
              onNavigate(item.id);
            }}
            title={collapsed ? item.label : undefined}
          >
            <Icon name={item.icon} size={16} />
            <span>{item.label}</span>
            {activeSection === item.id ? <span className="nav-active-mark" /> : null}
          </a>
        ))}
      </nav>

      <div className="sidebar-bottom">
        <div className="sidebar-bottom-title">
          <span className="sidebar-bottom-icon"><Icon name="radar" size={15} /></span>
          <span className="sidebar-bottom-copy">
            <strong>Local mode</strong>
            <small>API connected</small>
          </span>
        </div>
        <p>Data is loaded from the configured ConflictRadar API.</p>
      </div>
    </aside>
  );
}
