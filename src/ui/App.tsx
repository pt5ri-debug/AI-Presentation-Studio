import { BrainCircuit, FolderOpen, LayoutDashboard, Settings2 } from "lucide-react";

export default function App() {
  const version = window.desktop?.getAppVersion() ?? "development";

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><BrainCircuit size={22} /></div>
          <div><strong>AI Presentation Studio</strong><small>Training authoring platform</small></div>
        </div>
        <nav>
          <a className="active"><LayoutDashboard size={17} /> Overview</a>
          <a><FolderOpen size={17} /> Projects</a>
          <a><Settings2 size={17} /> Settings</a>
        </nav>
        <div className="sidebar-footer">Foundation build · {version}</div>
      </aside>
      <main className="main">
        <header className="topbar">
          <span>Workspace / Overview</span>
          <span className="status"><i /> Foundation initialized</span>
        </header>
        <section className="welcome">
          <p className="eyebrow">DESKTOP WORKSPACE</p>
          <h1>Build training presentations<br />with a structured AI workflow.</h1>
          <p className="intro">The project foundation is ready for the next development phase. Project planning, content generation, and slide production will be added in controlled milestones.</p>
          <div className="phase-card">
            <div><span className="phase-label">CURRENT MILESTONE</span><h2>Phase 0 · Project Foundation</h2></div>
            <span className="pill">Scaffold</span>
          </div>
          <div className="grid">
            <article><span>01</span><h3>Training Planner</h3><p>Organize days, topics, objectives, and durations.</p><small>Planned · Phase 2</small></article>
            <article><span>02</span><h3>Hybrid AI Engine</h3><p>Route approved tasks to local or cloud providers.</p><small>Planned · Phase 3</small></article>
            <article><span>03</span><h3>Slide Production</h3><p>Generate editable PowerPoint and PDF outputs.</p><small>Planned · Phase 5</small></article>
          </div>
        </section>
      </main>
    </div>
  );
}
