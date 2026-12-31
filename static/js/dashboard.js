const state = { events: [], sessions: [], charts: {} };

const PIE_COLORS = ["#fb923c", "#f472b6", "#60a5fa"];

const filterValues = () => ({
    session_id: document.getElementById("session-filter").value,
});

function getTheme() {
    return document.documentElement.getAttribute("data-theme") || "light";
}

function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("bagtracker-theme", theme);

    const moonIcon = document.getElementById("theme-icon-moon");
    const sunIcon = document.getElementById("theme-icon-sun");
    if (moonIcon && sunIcon) {
        moonIcon.hidden = theme === "dark";
        sunIcon.hidden = theme !== "dark";
    }

    if (state.charts["category-chart"]) {
        const borderColor = theme === "dark" ? "#111827" : "#ffffff";
        state.charts["category-chart"].data.datasets[0].borderColor = borderColor;
        state.charts["category-chart"].update("none");
    }
}

async function fetchJson(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`Request failed (${response.status})`);
    return response.json();
}

function setText(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
}

function updateChart(id, config) {
    if (state.charts[id]) state.charts[id].destroy();
    state.charts[id] = new Chart(document.getElementById(id), config);
}

function renderCategoryLegend(categories) {
    document.getElementById("category-legend").innerHTML = categories
        .map(
            (item, index) => `
            <div class="legend-row">
                <div class="legend-left">
                    <span class="legend-swatch" style="background:${PIE_COLORS[index]}"></span>
                    <span>${item.name}</span>
                </div>
                <strong>${item.value} (${item.percent}%)</strong>
            </div>`
        )
        .join("");
}

function renderRecords() {
    const search = document.getElementById("record-search").value.toLowerCase();
    const events = state.events.filter((event) =>
        Object.values(event).some((value) =>
            String(value).toLowerCase().includes(search)
        )
    );
    setText("records-count", `${events.length} event${events.length === 1 ? "" : "s"}`);
    document.getElementById("records-body").innerHTML = events
        .map(
            (event) => `
        <tr>
            <td>#${event.event_id}</td>
            <td>${String(event.session_id).slice(0, 8)}...</td>
            <td>Track ${event.tracking_id}</td>
            <td><span class="cat-pill cat-${event.category}">${event.category}</span></td>
            <td>${event.direction === "In" ? "Incoming" : "Outgoing"}</td>
            <td>${event.crossed_at}</td>
        </tr>`
        )
        .join("");
    document.getElementById("empty-records").hidden = events.length > 0;
}

function updateSelectedVideoPreview(sessionId) {
    const resultBox = document.getElementById("video-result");
    const videoEl = document.getElementById("output-video");
    const detailsEl = document.getElementById("result-details");
    const scopeLabel = document.getElementById("category-scope");

    if (!sessionId) {
        scopeLabel.textContent = state.sessions.length ? "All uploaded videos" : "No video selected";
        return;
    }

    const session = state.sessions.find((s) => s.session_id === sessionId);
    if (!session) return;

    scopeLabel.textContent = session.video_name;
    if (session.status === "completed" && session.output_video) {
        const filename = session.output_video.split(/[\\/]/).pop();
        const targetSrc = `/outputs/${filename}`;
        if (!videoEl.src.endsWith(targetSrc)) {
            videoEl.src = targetSrc;
        }
        detailsEl.textContent = `${session.frame_count || 0} frames, ${session.total_count || 0} unique baggage crossings.`;
        resultBox.hidden = false;
    } else {
        resultBox.hidden = true;
    }
}

function renderDashboardData(summary, events, sessionId) {
    const total = summary.kpis.total || 0;
    const categoryCounts = summary.category_counts || {};
    const suitcase = categoryCounts.Suitcase || 0;
    const backpack = categoryCounts.Backpack || 0;
    const handbag = categoryCounts.Handbag || 0;
    const carryonTotal = backpack + handbag;
    const incoming = summary.direction_counts.incoming || 0;
    const outgoing = summary.direction_counts.outgoing || 0;
    const suitcasePercent = total ? Math.round((suitcase / total) * 100) : 0;

    setText("kpi-total", total);
    setText("kpi-total-note", `${incoming} incoming · ${outgoing} outgoing`);
    setText("kpi-suitcase", suitcase);
    setText("kpi-suitcase-note", `${suitcasePercent}% of total bags`);
    setText("kpi-carryon", carryonTotal);
    setText("kpi-carryon-note", `${backpack} backpacks · ${handbag} handbags`);
    setText("mix-total", total);

    const categoryItems = [
        { name: "Suitcase", value: suitcase },
        { name: "Backpack", value: backpack },
        { name: "Handbag", value: handbag },
    ];
    const categoryTotal = categoryItems.reduce((sum, item) => sum + item.value, 0);
    categoryItems.forEach((item) => {
        item.percent = categoryTotal ? Math.round((item.value / categoryTotal) * 100) : 0;
    });

    renderCategoryLegend(categoryItems);
    const borderColor = getTheme() === "dark" ? "#111827" : "#ffffff";
    const chartValues = categoryTotal > 0 ? categoryItems.map((item) => item.value) : [1, 0, 0];
    const chartColors = categoryTotal > 0 ? PIE_COLORS : ["#e5e7eb", "#e5e7eb", "#e5e7eb"];

    updateChart("category-chart", {
        type: "doughnut",
        data: {
            labels: categoryItems.map((item) => item.name),
            datasets: [
                {
                    data: chartValues,
                    backgroundColor: chartColors,
                    borderColor,
                    borderWidth: 3,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            aspectRatio: 1,
            cutout: "68%",
            plugins: {
                legend: { display: false },
                tooltip: { enabled: categoryTotal > 0 },
            },
        },
    });

    const directionTotal = incoming + outgoing;
    const directionMaximum = Math.max(incoming, outgoing, 1);
    setText("direction-in-label", incoming);
    setText("direction-out-label", outgoing);
    setText("direction-in-pct", `${directionTotal ? Math.round((incoming / directionTotal) * 100) : 0}%`);
    setText("direction-out-pct", `${directionTotal ? Math.round((outgoing / directionTotal) * 100) : 0}%`);
    document.getElementById("direction-in-bar").style.width = `${(incoming / directionMaximum) * 100}%`;
    document.getElementById("direction-out-bar").style.width = `${(outgoing / directionMaximum) * 100}%`;

    state.events = events;
    renderRecords();
    updateSelectedVideoPreview(sessionId);
}

async function loadDashboard() {
    try {
        const { session_id } = filterValues();
        const params = new URLSearchParams();
        if (session_id) params.set("session_id", session_id);

        const [summary, events] = await Promise.all([
            fetchJson(`/api/dashboard?${params}`),
            fetchJson(`/api/events?${params}`),
        ]);

        renderDashboardData(summary, events, session_id);
        setText("connection-status", "Database connected");
    } catch (error) {
        setText("connection-status", "Connection error");
        console.error(error);
    }
}

async function loadSessions(preferredSessionId = null) {
    try {
        const sessions = await fetchJson("/api/sessions");
        state.sessions = sessions;
        const select = document.getElementById("session-filter");
        const previous = preferredSessionId ?? select.value;
        const isInitialLoad = preferredSessionId === null && select.options.length <= 1 && !select.value;

        select.innerHTML = '<option value="">All videos</option>';
        sessions.forEach((session) => {
            const option = document.createElement("option");
            option.value = session.session_id;
            option.textContent = `${session.video_name} (${session.status})`;
            select.appendChild(option);
        });

        if (previous && sessions.some((s) => s.session_id === previous)) {
            select.value = previous;
        } else if (isInitialLoad && sessions.length > 0) {
            select.value = sessions[0].session_id;
        }
    } catch (error) {
        console.error(error);
    }
}

document.getElementById("video").addEventListener("change", (event) => {
    const file = event.target.files[0];
    setText("file-label", file ? file.name : "Choose a baggage video");
});

document.getElementById("upload-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const button = document.getElementById("process-button");
    button.disabled = true;
    document.getElementById("processing-status").hidden = false;
    document.getElementById("video-result").hidden = true;
    document.getElementById("processing-state").textContent = "Queued";
    document.getElementById("status-message").textContent = "Uploading video...";

    try {
        const response = await fetch("/process", {
            method: "POST",
            body: new FormData(form),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not start processing.");

        await loadSessions(data.session_id);
        await loadDashboard();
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
    const timer = setInterval(async () => {
        try {
            const status = await fetchJson(`/process/${sessionId}/status`);
            stateLabel.textContent = status.status;
            message.textContent =
                status.status === "processing"
                    ? `Processing ${status.frame_count} frames...`
                    : status.status === "queued"
                        ? "Queued for processing..."
                        : status.status;
            document.getElementById("progress-bar").style.width =
                status.status === "completed"
                    ? "100%"
                    : status.status === "processing"
                        ? "75%"
                        : "15%";

            if (status.status === "completed" || status.status === "failed") {
                clearInterval(timer);
                button.disabled = false;
                statusBox.hidden = false;
                if (status.status === "completed") {
                    document.getElementById("output-video").src = status.video_url;
                    document.getElementById("result-details").textContent =
                        `${status.frame_count} frames, ${status.total_count} unique baggage crossings.`;
                    document.getElementById("video-result").hidden = false;
                    await loadSessions(sessionId);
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

document.querySelectorAll(".sidebar-nav .nav-item").forEach((link) => {
    link.addEventListener("click", () => {
        document.querySelectorAll(".sidebar-nav .nav-item").forEach((item) => item.classList.remove("active"));
        link.classList.add("active");
    });
});

document.getElementById("theme-toggle").addEventListener("click", () => {
    applyTheme(getTheme() === "dark" ? "light" : "dark");
});
document.getElementById("refresh-button").addEventListener("click", async () => {
    await loadSessions(document.getElementById("session-filter").value);
    await loadDashboard();
});
document.getElementById("record-search").addEventListener("input", renderRecords);
document.getElementById("session-filter").addEventListener("change", loadDashboard);

applyTheme(localStorage.getItem("bagtracker-theme") || "light");
loadSessions().then(loadDashboard);
