import { useState, useRef, useEffect } from "react";

// human-readable labels for each backend pipeline stage —
// used to render the live log, not to fake timing
const STAGE_LABELS = {
  parsing_resume: "parsing resume",
  parsed_resume: "resume parsed",
  fetching_jobs: "searching job boards",
  fetched_jsearch: "jsearch results in",
  fetched_naukri: "naukri results in",
  total_jobs: "jobs collected",
  extracting_skills: "extracting required skills",
  extracted_skills: "skill extraction complete",
  analyzing_gaps: "scoring gaps",
  analyzed_gaps: "gap analysis complete",
  recommending_skills: "ranking skills to learn",
  recommended_skills: "recommendations ready",
  complete: "done",
};

const API_BASE = "http://localhost:9000";

function MatchBar({ percent }) {
  let color = "#d29922";
  if (percent >= 60) color = "#3fb950";
  else if (percent < 35) color = "#f85149";

  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 6, fontFamily: "'JetBrains Mono', monospace", fontSize: 12, color }}>
      <span style={{ color: "#8b949e" }}>[</span>
      <span style={{ display: "inline-flex", width: 80, height: 8, background: "#21262d", borderRadius: 2, overflow: "hidden" }}>
        <span style={{ display: "block", width: `${percent}%`, height: "100%", background: color }} />
      </span>
      <span style={{ color: "#8b949e" }}>]</span>
      <span>{percent}%</span>
    </span>
  );
}

function UploadScreen({ onAnalyze, loading, error, events }) {
  const fileRef = useRef(null);
  const [fileName, setFileName] = useState("");
  const logEndRef = useRef(null);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [events]);

  const latestExtraction = [...events].reverse().find((e) => e.stage === "extracting_skills");

  return (
    <div style={styles.uploadWrap}>
      <div style={styles.uploadLeftPanel}>
        <div style={styles.uploadCard}>
          <div style={styles.uploadEyebrow}>$ ai-job-agent --analyze</div>
          <h1 style={styles.uploadTitle}>Drop your resume</h1>
          <p style={styles.uploadSub}>
            Parses your resume, pulls live job listings, and scores the gap between what you have and what they want.
          </p>

          <div
            style={styles.dropZone}
            onClick={() => fileRef.current.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              const f = e.dataTransfer.files[0];
              if (f) setFileName(f.name);
              if (f) fileRef.current.files = e.dataTransfer.files;
            }}
          >
            <input
              ref={fileRef}
              type="file"
              accept="application/pdf"
              style={{ display: "none" }}
              onChange={(e) => setFileName(e.target.files[0]?.name || "")}
            />
            <div style={{ fontSize: 13, color: "#8b949e" }}>
              {fileName ? `> ${fileName}` : "> drag a .pdf here, or click to browse"}
            </div>
          </div>

          <button
            style={{ ...styles.primaryBtn, opacity: loading ? 0.6 : 1 }}
            disabled={loading}
            onClick={() => {
              const f = fileRef.current.files[0];
              if (f) onAnalyze(f);
            }}
          >
            {loading ? "pipeline running..." : "run analysis →"}
          </button>

          {loading && latestExtraction && (
            <div style={styles.progressBarWrap}>
              <div style={styles.progressBarTrack}>
                <div
                  style={{
                    ...styles.progressBarFill,
                    width: `${Math.round((latestExtraction.current / latestExtraction.total) * 100)}%`,
                  }}
                />
              </div>
              <div style={styles.progressBarLabel}>
                extracting skills [{latestExtraction.current}/{latestExtraction.total}]
              </div>
            </div>
          )}

          {error && <div style={styles.errorBox}>{error}</div>}
        </div>
      </div>

      <div style={styles.uploadRightPanel}>
        <div style={styles.terminalPreview}>
          <div style={styles.terminalPreviewLine}>
            <span style={{ color: "#8b949e" }}>$</span> tail -f pipeline.log
          </div>
          <div style={{ height: 12 }} />

          {events.length === 0 && !loading && (
            <>
              <div style={styles.terminalPreviewLine}><span style={{ color: "#58a6ff" }}>resume_parser.py</span> — extracts skills, experience, education</div>
              <div style={styles.terminalPreviewLine}><span style={{ color: "#58a6ff" }}>job_fetcher.py</span> — pulls listings from jsearch + naukri</div>
              <div style={styles.terminalPreviewLine}><span style={{ color: "#58a6ff" }}>jd_extractor.py</span> — llama 3.1 8b reads every job description</div>
              <div style={styles.terminalPreviewLine}><span style={{ color: "#58a6ff" }}>gap_analyzer.py</span> — scores match %, filters by experience</div>
              <div style={styles.terminalPreviewLine}><span style={{ color: "#58a6ff" }}>resume_generator.py</span> — tailors a resume per job</div>
              <div style={{ height: 20 }} />
              <div style={{ color: "#3fb950", fontSize: 12 }}>● running on rx 9070 via vulkan — 100% local, 0 cost</div>
            </>
          )}

          {events.map((evt, i) => (
            <div
              key={i}
              style={{
                ...styles.terminalPreviewLine,
                color: evt.stage === "complete" ? "#3fb950" : "#c9d1d9",
              }}
            >
              <span style={{ color: "#58a6ff" }}>[{STAGE_LABELS[evt.stage] || evt.stage}]</span> {evt.message}
            </div>
          ))}
          <div ref={logEndRef} />
        </div>
      </div>
    </div>
  );
} function JobListItem({ job, active, onClick }) {
  return (
    <div
      onClick={onClick}
      style={{
        ...styles.jobListItem,
        background: active ? "#161b22" : "transparent",
        borderLeft: active ? "2px solid #58a6ff" : "2px solid transparent",
      }}
    >
      <div style={styles.jobTitleSmall}>{job.title}</div>
      <div style={styles.jobCompanySmall}>{job.company}</div>
      <MatchBar percent={job.match_percent} />
    </div>
  );
}

function GapPanel({ job, selectedSkills, onToggle, onGenerate, generating, generatedUrl }) {
  const allGaps = [
    ...(job.gap_categories?.quick || []),
    ...(job.gap_categories?.medium || []),
    ...(job.gap_categories?.longterm || []),
  ];

  const tierOf = (skill) => {
    if (job.gap_categories?.quick?.includes(skill)) return "quick";
    if (job.gap_categories?.medium?.includes(skill)) return "medium";
    return "longterm";
  };

  const tierLabel = { quick: "1-2 wks", medium: "1-3 mo", longterm: "3+ mo" };
  const tierColor = { quick: "#3fb950", medium: "#d29922", longterm: "#f85149" };

  return (
    <div style={styles.gapPanel}>
      <div style={styles.gapHeader}>gap skills</div>
      <div style={styles.gapSub}>check the ones you've actually learned</div>

      {allGaps.length === 0 && (
        <div style={{ fontSize: 13, color: "#3fb950", marginTop: 12 }}>
          no gaps — full skill match
        </div>
      )}

      <div style={{ marginTop: 12 }}>
        {allGaps.map((skill) => {
          const tier = tierOf(skill);
          const checked = selectedSkills.includes(skill);
          return (
            <label key={skill} style={styles.gapRow}>
              <input
                type="checkbox"
                checked={checked}
                onChange={() => onToggle(skill)}
                style={{ marginRight: 8 }}
              />
              <span style={{ flex: 1, fontSize: 13 }}>{skill}</span>
              <span style={{ fontSize: 11, color: tierColor[tier] }}>{tierLabel[tier]}</span>
            </label>
          );
        })}
      </div>

      <button
        style={{ ...styles.primaryBtn, marginTop: 16, width: "100%" }}
        onClick={onGenerate}
        disabled={generating}
      >
        {generating ? "generating pdf..." : "generate tailored resume →"}
      </button>

      {generatedUrl && (
        <a href={generatedUrl} download style={styles.downloadLink}>
          <i className="ti ti-download" style={{ marginRight: 6 }}></i>
          download resume.pdf
        </a>
      )}
    </div>
  );
}

function ResumePreview({ resume, job }) {
  if (!resume) return null;
  return (
    <div style={styles.resumePreview}>
      <div style={styles.resumeName}>{resume.name}</div>
      <div style={styles.resumeContact}>
        {[resume.phone, resume.email, resume.location].filter(Boolean).join("  •  ")}
      </div>
      <div style={{ marginBottom: 8 }}>
        <div style={styles.expCompany}>{job.title}</div>
        <div style={styles.expRole}>{job.company}</div>
        {job.url ? (
          <a href={job.url} target="_blank" rel="noopener noreferrer" style={styles.jobLink}>
            view job listing ↗
          </a>
        ) : (
          <span style={styles.expRole}>no listing link available</span>
        )}
      </div>

      <div style={styles.resumeSectionTitle}>matched for this role</div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 16 }}>
        {job.matched_skills.map((s) => (
          <span key={s} style={styles.skillPillMatched}>{s}</span>
        ))}
      </div>

      <div style={styles.resumeSectionTitle}>summary</div>
      <p style={styles.resumeText}>{resume.summary}</p>

      <div style={styles.resumeSectionTitle}>experience</div>
      {resume.experience?.map((exp, i) => (
        <div key={i} style={{ marginBottom: 12 }}>
          <div style={styles.expCompany}>{exp.company}</div>
          <div style={styles.expRole}>{exp.role} {exp.duration ? `| ${exp.duration}` : ""}</div>
          <ul style={styles.highlightList}>
            {exp.highlights?.map((h, j) => <li key={j}>{h}</li>)}
          </ul>
        </div>
      ))}
    </div>
  );
}

export default function App() {
  const [resume, setResume] = useState(null);
  const [jobs, setJobs] = useState(null);
  const [recommendations, setRecommendations] = useState(null);
  const [activeJobId, setActiveJobId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selectedSkills, setSelectedSkills] = useState({});
  const [generating, setGenerating] = useState(false);
  const [generatedUrls, setGeneratedUrls] = useState({});
  const [events, setEvents] = useState([]);

  const handleAnalyze = async (file) => {
    setLoading(true);
    setError("");
    setEvents([]);
    try {
      const formData = new FormData();
      formData.append("file", file);

      const res = await fetch(`${API_BASE}/analyze-stream`, { method: "POST", body: formData });
      if (!res.ok) throw new Error(`Server responded ${res.status}`);

      // the response body is a live stream of "data: {...}\n\n" chunks —
      // we read it incrementally instead of waiting for the whole thing
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });

        // SSE frames are separated by a blank line ("\n\n")
        const frames = buffer.split("\n\n");
        buffer = frames.pop(); // keep any incomplete trailing frame for next read

        for (const frame of frames) {
          if (!frame.startsWith("data: ")) continue;
          const json = frame.slice(6);
          const evt = JSON.parse(json);

          if (evt.stage === "complete") {
            const data = evt.result;
            setResume(data.resume);
            setJobs(data.jobs);
            setRecommendations(data.recommendations);
            setActiveJobId(data.jobs[0]?.job_id ?? null);
          } else {
            setEvents((prev) => [...prev, evt]);
          }
        }
      }
    } catch (e) {
      setError(`couldn't reach the agent — is the backend running? (${e.message})`);
    } finally {
      setLoading(false);
    }
  };

  const toggleSkill = (jobId, skill) => {
    setSelectedSkills((prev) => {
      const current = prev[jobId] || [];
      const next = current.includes(skill)
        ? current.filter((s) => s !== skill)
        : [...current, skill];
      return { ...prev, [jobId]: next };
    });
  };

  const handleGenerate = async (jobId) => {
    setGenerating(true);
    try {
      const res = await fetch(`${API_BASE}/generate-pdf`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          job_id: jobId,
          selected_gap_skills: selectedSkills[jobId] || [],
        }),
      });
      if (!res.ok) throw new Error(`Server responded ${res.status}`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      setGeneratedUrls((prev) => ({ ...prev, [jobId]: url }));
    } catch (e) {
      setError(`pdf generation failed — ${e.message}`);
    } finally {
      setGenerating(false);
    }
  };

  if (!jobs) {
    return <UploadScreen onAnalyze={handleAnalyze} loading={loading} error={error} events={events} />;
  }

  const activeJob = jobs.find((j) => j.job_id === activeJobId);

  return (
    <div style={styles.appShell}>
      <div style={styles.sidebar}>
        <div style={styles.sidebarHeader}>
          <div style={styles.sidebarEyebrow}>{jobs.length} matches found</div>
          <div style={styles.sidebarName}>{resume.name}</div>
        </div>
        <div style={styles.jobList}>
          {jobs.map((job) => (
            <JobListItem
              key={job.job_id}
              job={job}
              active={job.job_id === activeJobId}
              onClick={() => setActiveJobId(job.job_id)}
            />
          ))}
        </div>

        {recommendations?.length > 0 && (
          <div style={styles.skillsToLearn}>
            <div style={styles.sidebarEyebrow}>top skills to learn</div>
            {recommendations.slice(0, 5).map((r, i) => (
              <div key={i} style={styles.recRow}>
                <span style={{ color: "#58a6ff" }}>{i + 1}.</span> {r.skill}
                <span style={{ color: "#8b949e", fontSize: 11 }}> ({r.learn_in})</span>
              </div>
            ))}
          </div>
        )}
      </div>

      <div style={styles.mainPane}>
        {activeJob && <ResumePreview resume={resume} job={activeJob} />}
      </div>

      <div style={styles.rightPane}>
        {activeJob && (
          <GapPanel
            job={activeJob}
            selectedSkills={selectedSkills[activeJob.job_id] || []}
            onToggle={(skill) => toggleSkill(activeJob.job_id, skill)}
            onGenerate={() => handleGenerate(activeJob.job_id)}
            generating={generating}
            generatedUrl={generatedUrls[activeJob.job_id]}
          />
        )}
      </div>
    </div>
  );
}

const styles = {
  appShell: {
    display: "grid",
    gridTemplateColumns: "300px minmax(0, 1fr) 340px",
    height: "100vh",
    maxWidth: 1600,
    margin: "0 auto",
    background: "#0d1117",
    color: "#c9d1d9",
    fontFamily: "'Inter', sans-serif",
    borderLeft: "1px solid #21262d",
    borderRight: "1px solid #21262d",
  },
  uploadWrap: {
    minHeight: "100vh",
    background: "#0d1117",
    display: "grid",
    gridTemplateColumns: "1fr 1fr",
    fontFamily: "'Inter', sans-serif",
  },
  uploadLeftPanel: {
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    padding: "0 48px",
    background: "#0d1117",
  },
  uploadRightPanel: {
    display: "flex",
    alignItems: "flex-start",
    justifyContent: "center",
    background: "#010409",
    borderLeft: "1px solid #21262d",
    padding: "64px 48px",
    height: "100vh",
    overflowY: "auto",
  },
  uploadCard: { maxWidth: 460, width: "100%" },
  terminalPreview: {
    fontFamily: "'JetBrains Mono', monospace",
    fontSize: 13,
    maxWidth: 460,
  },
  terminalPreviewLine: {
    color: "#8b949e",
    lineHeight: 1.9,
  },
  uploadEyebrow: {
    fontFamily: "'JetBrains Mono', monospace",
    fontSize: 12,
    color: "#58a6ff",
    marginBottom: 12,
  },
  uploadTitle: { fontSize: 28, color: "#e6edf3", margin: "0 0 8px 0", fontWeight: 600 },
  uploadSub: { fontSize: 14, color: "#8b949e", lineHeight: 1.6, marginBottom: 24 },
  dropZone: {
    border: "1px dashed #30363d",
    borderRadius: 8,
    padding: 32,
    textAlign: "center",
    cursor: "pointer",
    marginBottom: 16,
    fontFamily: "'JetBrains Mono', monospace",
  },
  primaryBtn: {
    background: "#1f6feb",
    color: "#fff",
    border: "none",
    borderRadius: 6,
    padding: "10px 16px",
    fontSize: 14,
    fontWeight: 500,
    cursor: "pointer",
    width: "100%",
    fontFamily: "'JetBrains Mono', monospace",
  },
  progressBarWrap: {
    marginTop: 16,
  },
  progressBarTrack: {
    width: "100%",
    height: 6,
    background: "#21262d",
    borderRadius: 3,
    overflow: "hidden",
  },
  progressBarFill: {
    height: "100%",
    background: "#1f6feb",
    transition: "width 0.3s ease",
  },
  progressBarLabel: {
    marginTop: 6,
    fontFamily: "'JetBrains Mono', monospace",
    fontSize: 11,
    color: "#8b949e",
  },
  errorBox: {
    marginTop: 16,
    padding: 12,
    background: "#3d1418",
    border: "1px solid #f85149",
    borderRadius: 6,
    fontSize: 13,
    color: "#f85149",
  },
  sidebar: {
    borderRight: "1px solid #21262d",
    display: "flex",
    flexDirection: "column",
    overflowY: "auto",
  },
  sidebarHeader: { padding: "20px 16px 12px 16px" },
  sidebarEyebrow: {
    fontFamily: "'JetBrains Mono', monospace",
    fontSize: 11,
    color: "#8b949e",
    marginBottom: 4,
  },
  sidebarName: { fontSize: 15, fontWeight: 600, color: "#e6edf3" },
  jobList: { flex: 1, overflowY: "auto" },
  jobListItem: {
    padding: "10px 16px",
    cursor: "pointer",
    borderBottom: "1px solid #161b22",
  },
  jobTitleSmall: { fontSize: 13, fontWeight: 500, color: "#e6edf3", marginBottom: 2 },
  jobCompanySmall: { fontSize: 12, color: "#8b949e", marginBottom: 4 },
  skillsToLearn: { padding: 16, borderTop: "1px solid #21262d" },
  recRow: { fontSize: 12, color: "#c9d1d9", padding: "4px 0" },
  mainPane: { overflowY: "auto", borderRight: "1px solid #21262d" },
  resumePreview: { padding: 28, maxWidth: 640 },
  resumeName: { fontSize: 22, fontWeight: 600, color: "#e6edf3" },
  resumeContact: { fontSize: 12, color: "#8b949e", marginBottom: 20 },
  resumeSectionTitle: {
    fontFamily: "'JetBrains Mono', monospace",
    fontSize: 11,
    color: "#58a6ff",
    textTransform: "uppercase",
    letterSpacing: "0.05em",
    marginBottom: 8,
    marginTop: 20,
  },
  resumeText: { fontSize: 13, lineHeight: 1.6, color: "#c9d1d9" },
  skillPillMatched: {
    fontSize: 12,
    padding: "3px 10px",
    borderRadius: 12,
    background: "#0d2818",
    color: "#3fb950",
    border: "1px solid #1a4a2a",
  },
  expCompany: { fontSize: 14, fontWeight: 600, color: "#e6edf3" },
  expRole: { fontSize: 12, color: "#8b949e", fontStyle: "italic", marginBottom: 4 },
  highlightList: { margin: 0, paddingLeft: 18, fontSize: 12.5, lineHeight: 1.6, color: "#c9d1d9" },
  rightPane: { padding: 20, overflowY: "auto" },
  gapPanel: {},
  gapHeader: {
    fontFamily: "'JetBrains Mono', monospace",
    fontSize: 13,
    color: "#e6edf3",
    fontWeight: 600,
  },
  gapSub: { fontSize: 11, color: "#8b949e", marginBottom: 8 },
  gapRow: {
    display: "flex",
    alignItems: "center",
    padding: "8px 0",
    borderBottom: "1px solid #161b22",
    cursor: "pointer",
  },
  downloadLink: {
    display: "block",
    textAlign: "center",
    marginTop: 12,
    fontSize: 13,
    color: "#58a6ff",
    textDecoration: "none",
  },
  jobLink: { fontSize: 13, color: "#58a6ff", textDecoration: "none" },
};
