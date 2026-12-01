import React, { useCallback, useEffect, useState } from "react";
import {
  Activity, CarFront, Bus, Truck, ArrowDownUp, RefreshCw,
  Camera, Database, Clock3, Search, CheckCircle2, AlertCircle
} from "lucide-react";
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis,
  Tooltip, PieChart, Pie, Cell, CartesianGrid
} from "recharts";

const API = "http://localhost:8000";

const COLORS = [
  "#60a5fa", "#a78bfa", "#34d399", "#f59e0b",
  "#f87171", "#22d3ee", "#c084fc", "#94a3b8",
  "#fb923c", "#4ade80", "#e879f9", "#facc15"
];

const fmt = (n) => Number(n || 0).toLocaleString("en-IN");
const dateFmt = (value) =>
  value ? new Date(value).toLocaleString() : "—";

const NAV_ITEMS = [
  { id: "overview", label: "Overview", icon: Activity },
  { id: "detections", label: "Detections", icon: CarFront },
  { id: "crossings", label: "Crossings", icon: ArrowDownUp },
  { id: "cameras", label: "Cameras", icon: Camera }
];

function StatCard({ title, value, subtitle, icon: Icon, tone }) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <span>{title}</span>
        <span className={`stat-icon ${tone}`}><Icon size={19} /></span>
      </div>
      <div className="stat-value">{fmt(value)}</div>
      <div className="stat-subtitle">{subtitle}</div>
    </div>
  );
}

function SectionTitle({ title, subtitle, children }) {
  return (
    <div className="section-heading">
      <div>
        <h2>{title}</h2>
        <p>{subtitle}</p>
      </div>
      {children}
    </div>
  );
}

function DetectionTable({ detections, types, search, setSearch, vehicleFilter, setVehicleFilter }) {
  const filtered = detections.filter((item) => {
    const matchesType = !vehicleFilter || item.vehicle_type === vehicleFilter;
    const term = search.trim().toLowerCase();
    const matchesSearch = !term ||
      String(item.track_id).includes(term) ||
      String(item.event_id).includes(term) ||
      String(item.vehicle_color || "").toLowerCase().includes(term) ||
      String(item.vehicle_type || "").toLowerCase().includes(term);

    return matchesType && matchesSearch;
  });

  const vehicleIcon = (type) => {
    if (type === "bus") return Bus;
    if (type === "truck") return Truck;
    return CarFront;
  };

  return (
    <section className="panel table-panel">
      <SectionTitle
        title="Vehicle detection records"
        subtitle="Detection events stored in PostgreSQL by DeepStream"
      >
        <span className="record-count">{filtered.length} records</span>
      </SectionTitle>

      <div className="table-controls">
        <div className="search-box">
          <Search size={16} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search track ID, event ID, type or color..."
          />
        </div>

        <select
          value={vehicleFilter}
          onChange={(e) => setVehicleFilter(e.target.value)}
        >
          <option value="">All vehicle types</option>
          {types.map((item) => (
            <option key={item.vehicle_type} value={item.vehicle_type}>
              {item.vehicle_type}
            </option>
          ))}
        </select>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>EVENT ID</th>
              <th>TRACK ID</th>
              <th>VEHICLE</th>
              <th>COLOR</th>
              <th>CONFIDENCE</th>
              <th>DETECTED AT</th>
            </tr>
          </thead>
          <tbody>
            {filtered.slice(0, 100).map((item) => {
              const Icon = vehicleIcon(item.vehicle_type);

              return (
                <tr key={item.event_id}>
                  <td>#{item.event_id}</td>
                  <td>{item.track_id}</td>
                  <td>
                    <span className="vehicle-cell">
                      <Icon size={16} />
                      {item.vehicle_type}
                    </span>
                  </td>
                  <td>
                    <span className="color-tag">
                      {item.vehicle_color || "unknown"}
                    </span>
                  </td>
                  <td>
                    {item.confidence == null
                      ? "—"
                      : `${(item.confidence * 100).toFixed(1)}%`}
                  </td>
                  <td>{dateFmt(item.detected_at)}</td>
                </tr>
              );
            })}

            {!filtered.length && (
              <tr>
                <td colSpan="6" className="empty-row">
                  No matching detection records
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function CrossingsTable({ crossings }) {
  return (
    <section className="panel table-panel">
      <SectionTitle
        title="Vehicle line crossings"
        subtitle="Latest recorded vehicle movements and crossing directions"
      >
        <span className="record-count">{crossings.length} records</span>
      </SectionTitle>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>CROSSING ID</th>
              <th>TRACK ID</th>
              <th>VEHICLE</th>
              <th>DIRECTION</th>
              <th>CROSSED AT</th>
            </tr>
          </thead>
          <tbody>
            {crossings.map((item) => (
              <tr key={item.crossing_id}>
                <td>#{item.crossing_id}</td>
                <td>{item.track_id}</td>
                <td>{item.vehicle_type || "—"}</td>
                <td>
                  <span className="direction-tag">
                    {item.direction || "unknown"}
                  </span>
                </td>
                <td>{dateFmt(item.crossed_at)}</td>
              </tr>
            ))}

            {!crossings.length && (
              <tr>
                <td colSpan="5" className="empty-row">
                  No crossing records found
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function CamerasSection({ cameras, cameraActive }) {
  return (
    <section className="panel table-panel">
      <SectionTitle
        title="Registered cameras"
        subtitle="Camera records retrieved from PostgreSQL"
      >
        <span className="record-count">{cameras.length} cameras</span>
      </SectionTitle>

      {cameras.length ? (
        <div className="camera-list">
          {cameras.map((camera) => (
            <div className="camera-row" key={camera.camera_id}>
              <div className="camera-symbol">
                <Camera size={20} />
              </div>

              <div className="camera-info">
                <strong>{camera.camera_name || `Camera ${camera.camera_id}`}</strong>
                <small>Camera ID: {camera.camera_id}</small>
                <small>{camera.location || "Location not specified"}</small>
                {camera.rtsp_url && <small>{camera.rtsp_url}</small>}
              </div>

              <span className={`camera-badge ${cameraActive ? "recent" : "idle"}`}>
                {cameraActive ? "Recent activity" : "Idle"}
              </span>
            </div>
          ))}
        </div>
      ) : (
        <div className="empty-chart">No cameras registered in the database</div>
      )}
    </section>
  );
}

export default function App() {
  const [activeTab, setActiveTab] = useState("overview");

  const [summary, setSummary] = useState(null);
  const [types, setTypes] = useState([]);
  const [colors, setColors] = useState([]);
  const [directions, setDirections] = useState([]);
  const [detections, setDetections] = useState([]);
  const [crossings, setCrossings] = useState([]);
  const [cameras, setCameras] = useState([]);

  const [health, setHealth] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastRefresh, setLastRefresh] = useState(null);

  const [vehicleFilter, setVehicleFilter] = useState("");
  const [search, setSearch] = useState("");

  const loadData = useCallback(async () => {
    try {
      const endpoints = [
        "/health",
        "/api/dashboard/summary",
        "/api/analytics/vehicle-types",
        "/api/analytics/colors",
        "/api/analytics/directions",
        "/api/detections?limit=100",
        "/api/crossings?limit=100",
        "/api/cameras"
      ];

      const responses = await Promise.all(
        endpoints.map(async (path) => {
          const response = await fetch(API + path);
          if (!response.ok) {
            throw new Error(`${path}: HTTP ${response.status}`);
          }
          return response.json();
        })
      );

      setHealth(responses[0].status === "healthy");
      setSummary(responses[1]);
      setTypes(responses[2]);
      setColors(responses[3]);
      setDirections(responses[4]);
      setDetections(responses[5]);
      setCrossings(responses[6]);
      setCameras(responses[7]);

      setError("");
      setLastRefresh(new Date());
    } catch (err) {
      setHealth(false);
      setError(err.message || "Unable to connect to the API");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
    const timer = setInterval(loadData, 10000);
    return () => clearInterval(timer);
  }, [loadData]);

  const latestDetection = summary?.detections?.latest_detection;
  const ageSeconds = latestDetection
    ? (Date.now() - new Date(latestDetection).getTime()) / 1000
    : Infinity;

  const cameraActive = ageSeconds < 30;

  const currentPage = NAV_ITEMS.find((item) => item.id === activeTab);
  const pageTitle = {
    overview: "Vehicle Analytics Dashboard",
    detections: "Vehicle Detections",
    crossings: "Vehicle Crossings",
    cameras: "Camera Management"
  }[activeTab];

  const pageDescription = {
    overview: "Monitor vehicle detections, traffic flow and camera analytics.",
    detections: "Search and review vehicle detection events recorded by DeepStream.",
    crossings: "Review vehicles crossing the configured traffic counting line.",
    cameras: "View cameras registered in your vehicle analytics database."
  }[activeTab];

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Activity size={23} /></div>
          <div>
            <strong>VEHICLE<span>IQ</span></strong>
            <small>ANALYTICS PLATFORM</small>
          </div>
        </div>

        <div className="nav-label">WORKSPACE</div>

        {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={`nav-item ${activeTab === id ? "active" : ""}`}
            onClick={() => setActiveTab(id)}
            aria-current={activeTab === id ? "page" : undefined}
            style={{
              width: "100%",
              border: 0,
              background: activeTab === id ? undefined : "transparent",
              textAlign: "left",
              cursor: "pointer",
              fontFamily: "inherit"
            }}
          >
            <Icon size={18} />
            {label}
          </button>
        ))}

        <div className="sidebar-bottom">
          <div className="sidebar-status">
            <span className={`status-dot ${health ? "green" : "red"}`} />
            API {health ? "Connected" : "Disconnected"}
          </div>
          <small>DeepStream Vehicle Analytics</small>
          <small>Version 1.0.0</small>
        </div>
      </aside>

      <section className="main-area">
        <header className="topbar">
          <div>
            <div className="eyebrow">
              TRAFFIC INTELLIGENCE / {activeTab.toUpperCase()}
            </div>
            <h1>{pageTitle}</h1>
            <p className="top-description">{pageDescription}</p>
          </div>

          <button className="refresh-button" onClick={loadData}>
            <RefreshCw size={16} />
            Refresh
          </button>
        </header>

        {error && (
          <div className="error-banner">
            <AlertCircle size={18} />
            API connection issue: {error}
          </div>
        )}

        <div className="system-strip">
          <div className="system-item">
            <span className={`status-dot ${health ? "green" : "red"}`} />
            <span>Backend: {health ? "Connected" : "Disconnected"}</span>
          </div>

          <div className="system-item">
            <Database size={16} />
            <span>PostgreSQL: {health ? "Connected" : "Unavailable"}</span>
          </div>

          <div className="system-item">
            <span className={`status-dot ${cameraActive ? "green" : "amber"}`} />
            <span>
              Camera: {cameraActive ? "Recent detections" : "No recent detections"}
            </span>
          </div>

          <div className="system-item last-update">
            <Clock3 size={16} />
            <span>
              Updated: {lastRefresh ? lastRefresh.toLocaleTimeString() : "Waiting..."}
            </span>
          </div>
        </div>

        {loading && !summary ? (
          <div className="panel empty-chart">Loading vehicle analytics...</div>
        ) : (
          <>
            {activeTab === "overview" && (
              <>
                <SectionTitle
                  title="Traffic overview"
                  subtitle="Recorded events from your PostgreSQL database"
                />

                <div className="stats-grid">
                  <StatCard
                    title="Total detections"
                    value={summary?.detections?.total_detections}
                    subtitle={`${fmt(summary?.detections?.detections_24h)} in last 24 hours`}
                    icon={Activity}
                    tone="blue"
                  />
                  <StatCard
                    title="Total crossings"
                    value={summary?.crossings?.total_crossings}
                    subtitle={`${fmt(summary?.crossings?.crossings_24h)} in last 24 hours`}
                    icon={ArrowDownUp}
                    tone="purple"
                  />
                  <StatCard
                    title="Distinct track IDs"
                    value={summary?.detections?.distinct_track_ids}
                    subtitle="Across stored detection records"
                    icon={CarFront}
                    tone="green"
                  />
                  <StatCard
                    title="Registered cameras"
                    value={cameras.length}
                    subtitle="Configured in database"
                    icon={Camera}
                    tone="orange"
                  />
                </div>

                <div className="charts-grid">
                  <section className="panel">
                    <SectionTitle
                      title="Vehicle classification"
                      subtitle="Detection records grouped by vehicle type"
                    />
                    <div className="chart-area">
                      {types.length ? (
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart
                            data={types}
                            margin={{ top: 12, right: 12, left: 0, bottom: 4 }}
                          >
                            <CartesianGrid
                              strokeDasharray="3 3"
                              stroke="#263449"
                              vertical={false}
                            />
                            <XAxis
                              dataKey="vehicle_type"
                              stroke="#8291a8"
                              tickLine={false}
                              axisLine={false}
                            />
                            <YAxis
                              stroke="#8291a8"
                              tickLine={false}
                              axisLine={false}
                            />
                            <Tooltip
                              contentStyle={{
                                background: "#111c2d",
                                border: "1px solid #304158",
                                borderRadius: 8
                              }}
                            />
                            <Bar
                              dataKey="total"
                              fill="#60a5fa"
                              radius={[6, 6, 0, 0]}
                            />
                          </BarChart>
                        </ResponsiveContainer>
                      ) : (
                        <div className="empty-chart">No vehicle records found</div>
                      )}
                    </div>
                  </section>

                  <section className="panel">
                    <SectionTitle
                      title="Vehicle color distribution"
                      subtitle="Color classifications from detection records"
                    />
                    <div className="color-chart-layout">
                      <div className="donut-area">
                        {colors.length ? (
                          <ResponsiveContainer width="100%" height="100%">
                            <PieChart>
                              <Pie
                                data={colors}
                                dataKey="total"
                                nameKey="vehicle_color"
                                innerRadius={57}
                                outerRadius={88}
                                paddingAngle={2}
                              >
                                {colors.map((entry, index) => (
                                  <Cell
                                    key={entry.vehicle_color}
                                    fill={COLORS[index % COLORS.length]}
                                  />
                                ))}
                              </Pie>
                              <Tooltip
                                contentStyle={{
                                  background: "#111c2d",
                                  border: "1px solid #304158",
                                  borderRadius: 8
                                }}
                              />
                            </PieChart>
                          </ResponsiveContainer>
                        ) : (
                          <div className="empty-chart">No color data</div>
                        )}
                      </div>

                      <div className="legend">
                        {colors.slice(0, 7).map((item, i) => (
                          <div className="legend-row" key={item.vehicle_color}>
                            <span className="legend-name">
                              <i style={{ background: COLORS[i % COLORS.length] }} />
                              {item.vehicle_color}
                            </span>
                            <strong>{fmt(item.total)}</strong>
                          </div>
                        ))}
                        {colors.length > 7 && (
                          <small>+ {colors.length - 7} more categories</small>
                        )}
                      </div>
                    </div>
                  </section>
                </div>

                <div className="charts-grid lower-grid">
                  <section className="panel">
                    <SectionTitle
                      title="Traffic direction"
                      subtitle="Recorded line-crossing directions"
                    />
                    <div className="direction-list">
                      {directions.length ? (
                        directions.map((item) => (
                          <div className="direction-row" key={item.direction}>
                            <div className="direction-symbol">
                              <ArrowDownUp size={18} />
                            </div>
                            <span>{item.direction}</span>
                            <strong>{fmt(item.total)}</strong>
                          </div>
                        ))
                      ) : (
                        <div className="empty-chart">No crossing records found</div>
                      )}
                    </div>
                  </section>

                  <section className="panel camera-panel">
                    <SectionTitle
                      title="Camera registry"
                      subtitle="Cameras registered in PostgreSQL"
                    />
                    {cameras.map((camera) => (
                      <div className="camera-row" key={camera.camera_id}>
                        <div className="camera-symbol">
                          <Camera size={20} />
                        </div>
                        <div className="camera-info">
                          <strong>{camera.camera_name}</strong>
                          <small>{camera.location || "Location not specified"}</small>
                        </div>
                        <span className={`camera-badge ${cameraActive ? "recent" : "idle"}`}>
                          {cameraActive ? "Recent activity" : "Idle"}
                        </span>
                      </div>
                    ))}
                    {!cameras.length && (
                      <div className="empty-chart">No cameras registered</div>
                    )}
                  </section>
                </div>
              </>
            )}

            {activeTab === "detections" && (
              <DetectionTable
                detections={detections}
                types={types}
                search={search}
                setSearch={setSearch}
                vehicleFilter={vehicleFilter}
                setVehicleFilter={setVehicleFilter}
              />
            )}

            {activeTab === "crossings" && (
              <CrossingsTable crossings={crossings} />
            )}

            {activeTab === "cameras" && (
              <CamerasSection
                cameras={cameras}
                cameraActive={cameraActive}
              />
            )}
          </>
        )}

        <footer>
          <span>VEHICLEIQ · REAL-TIME VEHICLE ANALYTICS</span>
          <span>
            <CheckCircle2 size={14} />
            Data sourced from PostgreSQL via FastAPI
          </span>
        </footer>
      </section>
    </main>
  );
}
