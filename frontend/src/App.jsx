import { apiFetch, isPages, researchUrl } from "./http";

import { Component, lazy, Suspense, useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";
import {
  Activity,
  ArrowDown,
  ArrowUpRight,
  Dna,
  HeartPulse,
  Menu,
  Microscope,
  Network,
  ScanLine,
} from "lucide-react";
import "./App.css";

const Scene = lazy(() => import("./Scene"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const PrivateEntry = lazy(() => import("./research/PrivateEntry"));
const hosted = Boolean(document.querySelector('meta[name="ha-private"]'));

class SceneBoundary extends Component {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() { return this.state.failed ? null : this.props.children; }
}

gsap.registerPlugin(ScrollTrigger);

const clamp = (value, min = 0, max = 1) =>
  Math.min(max, Math.max(min, value));

function smoothstep(edge0, edge1, value) {
  const t = clamp((value - edge0) / (edge1 - edge0));
  return t * t * (3 - 2 * t);
}

// --------------------------------------------------
// STORY PANEL OPACITY
// --------------------------------------------------

function panelOpacity(progress, start, end) {
  const fadeIn = start === 0 ? 1 : smoothstep(start, start + 0.045, progress);
  const fadeOut = 1 - smoothstep(end - 0.045, end, progress);
  return clamp(fadeIn * fadeOut);
}

// --------------------------------------------------
// LANDING PAGE
// --------------------------------------------------

function LandingPage({ onOpenDashboard }) {
  const [accounts,setAccounts]=useState(false);
  useEffect(()=>{apiFetch('/api/workspace').then(res=>res.json()).then(w=>setAccounts(w.enabled)).catch(()=>{});},[]);
  const trackRef = useRef(null);
  const progressRef = useRef({ value: 0 });
  const [progress, setProgress] = useState(0);
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    const lenis = new Lenis({
      duration: 1.15,
      smoothWheel: !reducedMotion,
      wheelMultiplier: 0.85,
    });

    lenis.on("scroll", ScrollTrigger.update);

    const raf = (time) => {
      lenis.raf(time * 1000);
    };

    gsap.ticker.add(raf);
    gsap.ticker.lagSmoothing(0);

    const tween = gsap.to(progressRef.current, {
      value: 1,
      ease: "none",
      scrollTrigger: {
        trigger: trackRef.current,
        start: "top top",
        end: "bottom bottom",
        scrub: reducedMotion ? true : 1.4,
        onUpdate: (self) => {
          setProgress(self.progress);
        },
      },
    });

    ScrollTrigger.refresh();

    return () => {
      tween.scrollTrigger?.kill();
      tween.kill();
      gsap.ticker.remove(raf);
      lenis.destroy();
    };
  }, [reducedMotion]);

  const activeSection = Math.min(3, Math.floor(progress * 5));

  const sections = [
    { id: "overview", label: "OVERVIEW", href: "#overview" },
    { id: "data", label: "DATA", href: "#data" },
    { id: "research", label: "RESEARCH", href: "#research" },
    { id: "healthcare", label: "HEALTHCARE", href: "#healthcare" },
  ];

  const goToSection = (id) => {
    document.getElementById(id)?.scrollIntoView({
      behavior: reducedMotion ? "instant" : "smooth",
    });
    setMenuOpen(false);
  };

  return (
    <div className="health-app">
      {/* Persistent 3D background */}
      <div className="webgl-background">
        {!reducedMotion && <SceneBoundary>
          <Suspense fallback={null}><Scene progressRef={progressRef} /></Suspense>
        </SceneBoundary>}
      </div>

      {/* Scroll track */}
      <main className="scroll-track" ref={trackRef} id="story-track">
        {sections.map((section, index) => (
          <div
            key={section.id}
            id={section.id}
            className="scroll-marker"
            style={{ top: `${index ? index * 100 + 45 : 0}vh` }}
          />
        ))}
        <div className="scroll-marker" id="final" style={{ top: "500vh" }} />
      </main>

      {/* Fixed HUD */}
      <header className="hud">
        <div className="hud-top">
          <button
            className="brand"
            onClick={() => goToSection("overview")}
            aria-label="HealthAnalytics home"
          >
            <span className="brand-symbol">
              <Activity size={19} />
            </span>
            <span>
              HEALTH<span className="brand-accent">ANALYTICS</span>
              <small>BIOMEDICAL INTELLIGENCE SYSTEM</small>
            </span>
          </button>

          <nav className={`nav-pills ${menuOpen ? "nav-open" : ""}`}>
            {sections.map((section) => (
              <a
                key={section.id}
                href={section.href}
                onClick={(e) => { e.preventDefault(); goToSection(section.id); }}
                className={
                  section.id === sections[activeSection]?.id ? "active" : ""
                }
              >
                {section.label}
              </a>
            ))}
          </nav>

          {accounts&&<button className="landing-account" onClick={()=>onOpenDashboard("projects")}>Sign in / Register</button>}
          <button className="launch" onClick={() => onOpenDashboard("overview")}>
            Open dashboard <ArrowUpRight size={16}/>
          </button>

          <button
            className="mobile-menu"
            onClick={() => setMenuOpen(!menuOpen)}
            aria-label="Toggle navigation"
            aria-expanded={menuOpen}
          >
            <Menu size={21} />
          </button>
        </div>

        <div className="hud-corners">
          <div className="corner-readout corner-left">
            <span>ENVIRONMENT / 01</span>
            <strong>BIOMEDICAL INTELLIGENCE</strong>
            <small>VISUALIZATION MODE: ACTIVE</small>
          </div>

          <div className="corner-readout corner-right">
            <span>LIVE SCENE COORDINATES</span>
            <strong>Z: {(18 - progress * 93).toFixed(2)}</strong>
            <small>PROGRESS: {Math.round(progress * 100)}%</small>
          </div>
        </div>

        <div className="hud-bottom">
          <div className="hud-bottom-left">
            <span className="hud-label">SYSTEM STATUS</span>
            <span>RESEARCH / HEALTH / DATA</span>
          </div>

          <button
            className="scroll-indicator"
            onClick={() => goToSection(progress >= .8 ? "overview" : sections[activeSection+1]?.id || "final")}
          >
            <span>{progress >= .8 ? "BACK TO TOP" : "SCROLL TO EXPLORE"}</span>
            <ArrowDown size={15} />
          </button>

          <div className="hud-bottom-right">
            <span className="hud-label">SECTION</span>
            <strong>
              0{activeSection} <span>/ 03</span>
            </strong>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section
        className="story-panel hero-panel"
        style={{ opacity: panelOpacity(progress, 0, 0.205) }}
      >
        <div className="hero-eyebrow">
          <span className="eyebrow-line" />
          HEALTHANALYTICS  /  INTERACTIVE SHOWCASE
        </div>

        <h1>
          DECODING
          <br />
          <span>HUMAN HEALTH.</span>
        </h1>

        <p>
          Explore hospital admissions, patient outcomes and treatment costs.
        </p>

        {isPages && progress < 0.17 && (
          <div className="hero-data-links">
            <a href="#/data">Analyse your own file <ArrowUpRight size={15} /></a>
            {researchUrl && <a href={researchUrl} target="_blank" rel="noopener noreferrer">
              Private workspace <ArrowUpRight size={15} />
            </a>}
          </div>
        )}

        <div className="hero-bottom-tag">
          <Dna size={16} />
          <span>1,500 SYNTHETIC HOSPITAL RECORDS</span>
        </div>
      </section>

      {/* Cellular intelligence */}
      <section
        className="story-panel content-panel panel-right"
        style={{ opacity: panelOpacity(progress, 0.195, 0.405) }}
      >
        <div className="content-box">
          <span className="section-kicker">01 // DATA WORKSPACE</span>
          <h2>
            EXPLORE
            <br />
            THE <span>DATA.</span>
          </h2>
          <p>
            Search the demonstration records, inspect each field and review data quality checks.
          </p>
          <div className="feature-line">
            <ScanLine size={17} />
            <span>DATASET EXPLORER</span>
          </div>
          <div className="large-counter">
            01 <span>/ 03</span>
          </div>
        </div>
      </section>

      {/* Research intelligence */}
      <section
        className="story-panel content-panel panel-left"
        style={{ opacity: panelOpacity(progress, 0.395, 0.605) }}
      >
        <div className="content-box">
          <span className="section-kicker">02 // RESEARCH INTELLIGENCE</span>
          <h2>
            COMPARE
            <br />
            <span>GROUPS.</span>
          </h2>
          <p>
            Choose measurements, compare groups and explore correlations with interactive charts.
          </p>
          <div className="feature-line">
            <Network size={17} />
            <span>COMPUTATIONAL RESEARCH ANALYTICS</span>
          </div>
          <div className="large-counter">
            02 <span>/ 03</span>
          </div>
        </div>
      </section>

      {/* Healthcare intelligence */}
      <section
        className="story-panel content-panel panel-right"
        style={{ opacity: panelOpacity(progress, 0.595, 0.805) }}
      >
        <div className="content-box">
          <span className="section-kicker">03 // HEALTHCARE INTELLIGENCE</span>
          <h2>
            DATA INTO
            <br />
            <span>DECISIONS.</span>
          </h2>
          <p>
            Discover interactive hospital analytics, patient
            outcome exploration and public-health data
            visualization.
          </p>
          <div className="feature-line">
            <HeartPulse size={17} />
            <span>HEALTHCARE DATA INTELLIGENCE</span>
          </div>
          <div className="large-counter">
            03 <span>/ 03</span>
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section
        className="story-panel final-panel"
        inert={progress < 0.8}
        style={{ opacity: panelOpacity(progress, 0.795, 1.05) }}
      >
        <div className="final-content">
          <span className="section-kicker">HEALTHANALYTICS · 4.0.0 RC 1</span>

          <h2>
            EXPLORE THE
            <br />
            <span>SCIENCE OF DATA.</span>
          </h2>

          <p>
            Explore simulated hospital and follow-up studies. Start without an account.
          </p>

          <div className="cta-grid">
            <button
              className="cta-card"
              onClick={() => onOpenDashboard("hospital")}
            >
              <Activity size={21} />
              <strong>HOSPITAL ANALYTICS</strong>
              <span>OUTCOMES & PERFORMANCE</span>
              <ArrowUpRight size={17} />
            </button>

            <button
              className="cta-card"
              onClick={() => onOpenDashboard("research")}
            >
              <Microscope size={21} />
              <strong>RESEARCH INSIGHTS</strong>
              <span>BIOMEDICAL DATA ANALYSIS</span>
              <ArrowUpRight size={17} />
            </button>

            <button
              className="cta-card"
              onClick={() => onOpenDashboard("public-health")}
            >
              <HeartPulse size={21} />
              <strong>PUBLIC HEALTH</strong>
              <span>POPULATION-LEVEL INSIGHTS</span>
              <ArrowUpRight size={17} />
            </button>

            <button
              className="cta-card"
              onClick={() => onOpenDashboard("data")}
            >
              <Dna size={21} />
              <strong>DATA INTELLIGENCE</strong>
              <span>SCIENTIFIC EXPLORATION</span>
              <ArrowUpRight size={17} />
            </button>
          </div>

          <div className="final-footnote">
            <button onClick={()=>onOpenDashboard("guide")}>Guides &amp; methodology</button>
            <button onClick={()=>onOpenDashboard("models")}>For researchers</button>
            <button onClick={()=>onOpenDashboard("projects")}>Institutional projects</button>
            {import.meta.env.VITE_REPOSITORY_URL?.startsWith("https://github.com/") && <a href={import.meta.env.VITE_REPOSITORY_URL}>GitHub</a>}
          </div>
        </div>
      </section>
    </div>
  );
}

// --------------------------------------------------
// MAIN APPLICATION
// --------------------------------------------------

function dashboardRoute() {
  return location.hash.startsWith("#/") ? location.hash.slice(2) || "overview" : "";
}

export default function App() {
  const [route, setRoute] = useState(dashboardRoute);
  const [localFile, setLocalFile] = useState(false);
  useEffect(() => {
    const activate = () => {
      setLocalFile(true);
      location.hash = "/data";
      window.scrollTo(0, 0);
    };
    window.addEventListener("ha-local-dataset", activate);
    const changePage = () => {
      setRoute(dashboardRoute());
      window.scrollTo({ top: 0, behavior: "instant" });
    };
    window.addEventListener("hashchange", changePage);
    return () => {
      window.removeEventListener("hashchange", changePage);
      window.removeEventListener("ha-local-dataset", activate);
    };
  }, []);

  if (hosted) return (
    <Suspense fallback={<p role="status" className="launch-loader">Opening private workspace…</p>}>
      <PrivateEntry>
        <Dashboard initialModule={route || "projects"} onReturnHome={() => { location.hash = "/projects"; }} />
      </PrivateEntry>
    </Suspense>
  );
  if (!route) return <LandingPage onOpenDashboard={id => { location.hash = "/" + id; }} />;
  return <Suspense fallback={<p role="status" className="launch-loader">Loading dashboard…</p>}>
    <Dashboard key={String(localFile)} localFile={localFile} initialModule={route}
      onReturnHome={() => { location.hash = ""; }} />
  </Suspense>;
}
