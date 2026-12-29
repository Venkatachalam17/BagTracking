const state = {
    events: [],
    sortKey: "event_id",
    sortDirection: 1,
    charts: {},
};

const filterValues = () => ({
    session_id: document.getElementById("session-filter").value,
    category: document.getElementById("category-filter").value,
    direction: document.getElementById("direction-filter").value,
    start_date: document.getElementById("date-from").value,
    end_date: document.getElementById("date-to").value,
});

async function fetchJson(url) {
    const response = await fetch(url);
    if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.detail || "The request failed.");
    }
    return response.json();
}

function chartConfig(type, labels, values, colors, label) {
    return {
        type,
        data: {
            labels,
            datasets: [{
                label,
                data: values,
                backgroundColor: colors,
                borderColor: colors,
                borderWidth: type === "line" ? 2 : 1,
                fill: type === "line",
                tension: 0.35,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: type !== "bar" } },
            scales: type === "line" || type === "bar" ? {
                x: { ticks: { color: "#94a9c2" }, grid: { color: "#26394f" } },
                y: { beginAtZero: true, ticks: { color: "#94a9c2" }, grid: { color: "#26394f" } },
            } : {},
        },
    };
}

function updateChart(id, config) {
    const canvas = document.getElementById(id);
    if (state.charts[id]) state.charts[id].destroy();
    state.charts[id] = new Chart(canvas, config);
}

function setText(id, value) {
    document.getElementById(id).textContent = value;
}

async function loadDashboard() {
    try {
        const params = new URLSearchParams(filterValues());
        Object.keys(filterValues()).forEach((key) => {
            if (!params.get(key)) params.delete(key);
        });
        const [summary, events] = await Promise.all([
            fetchJson(`/api/dashboard?${params}`),
            fetchJson(`/api/events?${params}`),
        ]);

        const kpis = summary.kpis;
        setText("kpi-total", kpis.total);
        setText("kpi-suitcase", kpis.Suitcase);
        setText("kpi-backpack", kpis.Backpack);
        setText("kpi-handbag", kpis.Handbag);
        setText("kpi-incoming", kpis.incoming);
        setText("kpi-outgoing", kpis.outgoing);

        const category = summary.category_counts;
        updateChart("category-chart", chartConfig(
            "doughnut",
            ["Suitcase", "Backpack", "Handbag"],
            [category.Suitcase, category.Backpack, category.Handbag],
            ["#3ea6ff", "#9b79ff", "#ffc857"],
            "Baggage",
        ));

        const direction = summary.direction_counts;
        updateChart("direction-chart", chartConfig(
            "bar",
            ["Incoming", "Outgoing"],
            [direction.incoming, direction.outgoing],
            ["#31d59c", "#ffc857"],
            "Baggage",
        ));

        const traffic = summary.traffic;
        updateChart("traffic-chart", chartConfig(
            "line",
            traffic.map((row) => new Date(row.interval_start).toLocaleString()),
            traffic.map((row) => row.baggage_count),
            ["#3ea6ff"],
            "Baggage per interval",
        ));
        setText("peak-label", summary.peak
            ? `Peak: ${summary.peak.baggage_count} at ${new Date(summary.peak.interval_start).toLocaleTimeString()}`
            : "No peak data");

        state.events = events;
        renderRecords();
        setText("connection-status", "Database connected");
    } catch (error) {
        setText("connection-status", "Connection error");
        console.error(error);
    }
}

async function loadSessions() {
    try {
        const sessions = await fetchJson("/api/sessions");
        const select = document.getElementById("session-filter");
        const current = select.value;
        select.innerHTML = '<option value="">All sessions</option>';
        sessions.forEach((session) => {
            const option = document.createElement("option");
            option.value = session.session_id;
            option.textContent = `${session.video_name} (${session.status})`;
            select.appendChild(option);
        });
        select.value = current;
    } catch (error) {
        console.error(error);
    }
}

function renderRecords() {
    const search = document.getElementById("record-search").value.toLowerCase();
    const sorted = [...state.events]
        .filter((event) => Object.values(event).some((value) =>
            String(value).toLowerCase().includes(search)))
        .sort((a, b) => String(a[state.sortKey]).localeCompare(
            String(b[state.sortKey]), undefined, { numeric: true }) * state.sortDirection);

    const body = document.getElementById("records-body");
    body.innerHTML = sorted.map((event) => `
        <tr>
            <td>${event.event_id}</td>
            <td title="${event.session_id}">${event.session_id.slice(0, 8)}...</td>
            <td>${event.tracking_id}</td>
            <td>${event.category}</td>
            <td class="${event.direction === "In" ? "direction-in" : "direction-out"}">${event.direction === "In" ? "Incoming" : "Outgoing"}</td>
            <td>${event.crossed_at}</td>
        </tr>`).join("");
    document.getElementById("empty-records").hidden = sorted.length > 0;
}

document.getElementById("upload-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const button = document.getElementById("process-button");
    button.disabled = true;
    document.getElementById("processing-status").hidden = false;
    document.getElementById("processing-state").textContent = "Queued";
    document.getElementById("status-message").textContent = "Uploading video...";

    try {
        const response = await fetch("/process", { method: "POST", body: new FormData(form) });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not start processing.");
        pollStatus(data.session_id);
    } catch (error) {
        document.getElementById("status-message").textContent = error.message;
        button.disabled = false;
    }
});

async function pollStatus(sessionId) {
    const statusBox = document.getElementById("processing-status");
    const stateLabel = document.getElementById("processing-state");
    const message = document.getElementById("status-message");
    const button = document.getElementById("process-button");
    let timer;

    timer = setInterval(async () => {
        try {
            const status = await fetchJson(`/process/${sessionId}/status`);
            stateLabel.textContent = status.status;
            message.textContent = status.status === "processing"
                ? `Processing ${status.frame_count} frames...`
                : status.status === "queued" ? "Queued for processing..." : status.status;
            document.getElementById("progress-bar").style.width =
                status.status === "completed" ? "100%" : status.status === "processing" ? "100%" : "15%";
            document.getElementById("progress-bar").style.animation =
                status.status === "processing" ? "pulse 1.2s infinite" : "none";

            if (status.status === "completed" || status.status === "failed") {
                clearInterval(timer);
                button.disabled = false;
                statusBox.hidden = false;
                if (status.status === "completed") {
                    const result = document.getElementById("video-result");
                    document.getElementById("output-video").src = status.video_url;
                    document.getElementById("result-details").textContent =
                        `${status.frame_count} frames, ${status.total_count} unique baggage crossings.`;
                    result.hidden = false;
                    await loadSessions();
                    await loadDashboard();
                } else {
                    message.textContent = `Processing failed: ${status.error || "Unknown error"}`;
                }
            }
        } catch (error) {
            clearInterval(timer);
            message.textContent = error.message;
            button.disabled = false;
        }
    }, 1500);
}

document.getElementById("refresh-button").addEventListener("click", () => {
    loadSessions();
    loadDashboard();
});
document.getElementById("apply-filters").addEventListener("click", loadDashboard);
document.getElementById("record-search").addEventListener("input", renderRecords);
document.getElementById("session-filter").addEventListener("change", loadDashboard);
document.querySelectorAll("th[data-sort]").forEach((header) => {
    header.addEventListener("click", () => {
        const key = header.dataset.sort;
        state.sortDirection = state.sortKey === key ? -state.sortDirection : 1;
        state.sortKey = key;
        renderRecords();
    });
});

loadSessions();
loadDashboard();
