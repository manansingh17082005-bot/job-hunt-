const API_BASE = "http://127.0.0.1:8000";
const findJobsBtn = document.getElementById("findJobsBtn");
const jobList = document.getElementById("jobList");
const searchInput = document.getElementById("searchInput");
const regionFilter = document.getElementById("regionFilter");
const sortFilter = document.getElementById("sortFilter");
let allJobs = [];
let savedJobs = new Set();
let applications = {};
let activeJobsController = null;
let jobsRequestNumber = 0;

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[char]);
}

function isRemote(job) {
    return /\bremote\b|\bwork from home\b|\bwfh\b|\bfully distributed\b/i
        .test(`${job.location || ""} ${job.description || ""}`);
}

function updateStats() {
    document.getElementById("discoveredCount").textContent = allJobs.length;
    document.getElementById("savedCount").textContent = savedJobs.size;
    const statuses = Object.values(applications).map(x => x.status);
    document.getElementById("appliedCount").textContent =
        statuses.filter(x => ["Applied", "Interview", "Offer"].includes(x)).length;
    document.getElementById("interviewCount").textContent =
        statuses.filter(x => x === "Interview").length;
}

function renderJobs() {
    const term = searchInput.value.toLowerCase().trim();
    let rows = allJobs.filter(job => {
        const haystack = [job.title, job.company, job.category, job.location,
            job.description, ...(job.matched_skills || [])].join(" ").toLowerCase();
        return (!term || haystack.includes(term)) &&
            (regionFilter.value !== "remote" || isRemote(job));
    });
    if (sortFilter.value === "title") {
        rows.sort((a, b) => (a.title || "").localeCompare(b.title || ""));
    } else {
        rows.sort((a, b) => (b.match_score || 0) - (a.match_score || 0));
    }
    document.getElementById("resultsCount").textContent = `${rows.length} opportunities`;
    if (!rows.length) {
        jobList.innerHTML = `<div class="empty-state"><h3>No matching jobs found.</h3>
            <p>Try another keyword or location filter.</p></div>`;
        return;
    }
    jobList.innerHTML = rows.map(job => {
        const id = String(job.id);
        const app = applications[id];
        const url = (() => {
            try { const u = new URL(job.url || ""); return ["http:", "https:"].includes(u.protocol) ? u.href : ""; }
            catch { return ""; }
        })();
        const skills = (job.matched_skills || []).map(s => `<span>${escapeHTML(s)}</span>`).join("");
        return `<article class="job-card">
            <div class="job-top"><div><h3>${escapeHTML(job.title)}</h3>
            <p class="job-company">${escapeHTML(job.company)} · ${escapeHTML(job.source)}</p></div>
            <div class="match-score">${escapeHTML(job.match_score || 0)}% Match</div></div>
            <div class="job-details">
            <span>📍 ${escapeHTML(job.location)}</span><span>${escapeHTML(job.category)}</span>
            <span>Salary: ${escapeHTML(job.salary)}</span><span>${escapeHTML(app?.status || "Not tracked")}</span></div>
            <div class="job-skills">${skills || "<span>Skills not specified</span>"}</div>
            <p class="job-description">${escapeHTML(job.description || "No description available.")}</p>
            <div class="job-actions">
            ${url ? `<a class="apply-btn" href="${escapeHTML(url)}" target="_blank" rel="noopener noreferrer">View & Apply ↗</a>` : `<span class="muted">Application link unavailable</span>`}
            <button data-action="save" data-id="${escapeHTML(id)}">${savedJobs.has(id) ? "★ Saved" : "☆ Save Job"}</button>
            <button data-action="track" data-id="${escapeHTML(id)}">Add to tracker</button>
            <button data-action="request" data-id="${escapeHTML(id)}">Request application approval</button>
            </div></article>`;
    }).join("");
}

async function loadApplications() {
    const response = await fetch(`${API_BASE}/applications`);
    if (!response.ok) throw new Error("Could not load saved applications.");
    const data = await response.json();
    applications = {};
    savedJobs = new Set();
    (data.applications || []).forEach(item => {
        applications[item.job_id] = item;
        if (item.status === "Saved") savedJobs.add(item.job_id);
    });
    renderTracker();
    updateStats();
}

function renderTracker() {
    const tracker = document.getElementById("trackerList");
    const items = Object.values(applications);
    if (!items.length) {
        tracker.innerHTML = '<p class="muted">Save a job or track an application to start.</p>';
        return;
    }
    tracker.innerHTML = items.map(item => `<div class="tracker-item">
        <div><strong>${escapeHTML(item.title)}</strong><small>${escapeHTML(item.company)} · ${escapeHTML(item.location)}</small></div>
        <select data-action="status" data-id="${escapeHTML(item.job_id)}">
        ${["Saved","Not applied","Applied","Interview","Rejected","Offer"].map(s =>
            `<option value="${s}" ${item.status === s ? "selected" : ""}>${s}</option>`).join("")}
        </select>
        <button data-action="delete" data-id="${escapeHTML(item.job_id)}">Remove</button>
        </div>`).join("");
}

async function fetchJobs() {
    const requestNumber = ++jobsRequestNumber;
    if (activeJobsController) activeJobsController.abort();
    activeJobsController = new AbortController();

    findJobsBtn.disabled = true;
    findJobsBtn.textContent = "Searching...";
    const status = document.getElementById("feedStatus");
    status.textContent = "Searching job sources...";
    jobList.innerHTML = `
        <div class="loading-state">
            <div class="loading-spinner"></div>
            <h3>Searching across job sources</h3>
            <p>Collecting listings and matching them to your preferences. This may take a few seconds.</p>
        </div>`;

    try {
        const params = new URLSearchParams({
            keyword: searchInput.value.trim(),
            region: regionFilter.value,
            roles: document.getElementById("preferredRoles")?.value || "",
            skills: document.getElementById("preferredSkills")?.value || ""
        });
        const response = await fetch(`${API_BASE}/jobs?${params}`, {
            signal: activeJobsController.signal,
            headers: { "Accept": "application/json" }
        });
        if (!response.ok) {
            let detail = "";
            try { detail = (await response.json()).detail || ""; } catch (_) {}
            throw new Error(detail || `Job search failed (${response.status})`);
        }
        const data = await response.json();
        if (requestNumber !== jobsRequestNumber) return;
        allJobs = Array.isArray(data.jobs) ? data.jobs : [];
        const sources = data.sources_checked || [];
        const fetched = Number(data.total_fetched || 0);
        status.textContent = `${allJobs.length} matches · ${fetched} fetched · ${sources.length} sources`;
        status.title = sources.length ? "Sources: " + sources.join(", ") : "No job sources responded.";
        renderJobs();
        updateStats();
        if (data.source_errors?.length) {
            console.warn("Job feed errors:", data.source_errors);
            status.title += " | Issues: " + data.source_errors.join(" | ");
        }
        if (!allJobs.length) {
            const reason = data.source_errors?.length
                ? "Some job sources could not be reached. Try again shortly or review the source status."
                : "Sources responded, but no listings matched these role preferences. Try adding related job titles or broadening your skills.";
            jobList.innerHTML = `<div class="empty-state"><h3>No relevant jobs found yet.</h3><p>${escapeHTML(reason)}</p></div>`;
        }
    } catch (error) {
        if (error.name === "AbortError" || requestNumber !== jobsRequestNumber) return;
        status.textContent = "Search failed";
        jobList.innerHTML = `<div class="empty-state"><h3>Unable to complete job search.</h3><p>${escapeHTML(error.message)}. Check that the backend is running, then try again.</p></div>`;
    } finally {
        if (requestNumber === jobsRequestNumber) {
            findJobsBtn.disabled = false;
            findJobsBtn.textContent = "Discover Jobs";
        }
    }
}

const savedRoles = localStorage.getItem("jobhunt_preferred_roles");
const savedSkills = localStorage.getItem("jobhunt_preferred_skills");
if (savedRoles && document.getElementById("preferredRoles")) document.getElementById("preferredRoles").value = savedRoles;
if (savedSkills && document.getElementById("preferredSkills")) document.getElementById("preferredSkills").value = savedSkills;
document.getElementById("preferredRoles")?.addEventListener("change", event => localStorage.setItem("jobhunt_preferred_roles", event.target.value));
document.getElementById("preferredSkills")?.addEventListener("change", event => localStorage.setItem("jobhunt_preferred_skills", event.target.value));
findJobsBtn.addEventListener("click", fetchJobs);
document.getElementById("savePreferencesBtn")?.addEventListener("click", () => {
    localStorage.setItem("jobhunt_preferred_roles", document.getElementById("preferredRoles")?.value || "");
    localStorage.setItem("jobhunt_preferred_skills", document.getElementById("preferredSkills")?.value || "");
    fetchJobs();
});
searchInput.addEventListener("input", renderJobs);
regionFilter.addEventListener("change", renderJobs);
sortFilter.addEventListener("change", renderJobs);

jobList.addEventListener("click", async event => {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    const job = allJobs.find(x => String(x.id) === button.dataset.id);
    if (!job) return;
    const id = String(job.id);
    try {
        if (button.dataset.action === "request") {
            const response = await fetch(`${API_BASE}/approvals`, {
                method: "POST", headers: {"Content-Type":"application/json"},
                body: JSON.stringify({
                    action: "Job application submission",
                    job_title: job.title || "Untitled",
                    company: job.company || "",
                    destination: job.url || "",
                    details: "Review this job and the application information before submitting. This request does not submit anything automatically."
                })
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Could not create approval request.");
            alert(result.approval.notification_status === "sent"
                ? "Approval email sent. Nothing has been submitted."
                : "Approval request created, but email is not configured or delivery failed. Nothing has been submitted.");
            await loadApprovals();
            return;
        }
        if (button.dataset.action === "save" || button.dataset.action === "track") {
            const status = "Saved";
            const response = await fetch(`${API_BASE}/applications`, {
                method: "POST", headers: {"Content-Type":"application/json"},
                body: JSON.stringify({
                    job_id: id, title: job.title || "Untitled", company: job.company || "",
                    location: job.location || "", url: job.url || "", status
                })
            });
            if (!response.ok) throw new Error("Could not save this job.");
        }
        await loadApplications();
        renderJobs();
    } catch (error) { alert(error.message); }
});

document.getElementById("trackerList").addEventListener("change", async event => {
    const select = event.target.closest('select[data-action="status"]');
    if (!select) return;
    const response = await fetch(`${API_BASE}/applications/${encodeURIComponent(select.dataset.id)}`, {
        method: "PATCH", headers: {"Content-Type":"application/json"},
        body: JSON.stringify({status: select.value})
    });
    if (!response.ok) { alert("Could not update application status."); return; }
    await loadApplications();
    renderJobs();
});

document.getElementById("trackerList").addEventListener("click", async event => {
    const button = event.target.closest('button[data-action="delete"]');
    if (!button) return;
    const response = await fetch(`${API_BASE}/applications/${encodeURIComponent(button.dataset.id)}`, {method:"DELETE"});
    if (!response.ok) { alert("Could not remove application."); return; }
    await loadApplications();
    renderJobs();
});

const resumeFile = document.getElementById("resumeFile");
const analyzeResumeBtn = document.getElementById("analyzeResumeBtn");
const resumeStatus = document.getElementById("resumeStatus");
const resumeResults = document.getElementById("resumeResults");
const aiReviewResult = document.getElementById("aiReviewResult");

analyzeResumeBtn.addEventListener("click", async () => {
    const file = resumeFile.files[0];
    if (!file || !file.name.toLowerCase().endsWith(".pdf")) {
        resumeStatus.textContent = "Please select a PDF resume first.";
        return;
    }
    const formData = new FormData();
    formData.append("file", file);
    formData.append("target_job", document.getElementById("targetJobInput")?.value || "");
    analyzeResumeBtn.disabled = true;
    analyzeResumeBtn.textContent = "Analyzing...";
    resumeStatus.textContent = "Reading resume and requesting AI review...";
    resumeResults.innerHTML = "";
    aiReviewResult.style.display = "none";
    try {
        const response = await fetch(`${API_BASE}/analyze-resume`, {method:"POST", body:formData});
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Resume analysis failed.");
        const a = data.analysis || {};
        const skills = (a.skills_found || []).map(s => `<span>${escapeHTML(s)}</span>`).join("") || "<p>No recognized skills found.</p>";
        const sections = (a.sections_found || []).map(s => `<li>${escapeHTML(s)}</li>`).join("") || "<li>No standard sections detected.</li>";
        const suggestions = (a.suggestions || []).map(s => `<p class="resume-suggestion">• ${escapeHTML(s)}</p>`).join("") || "<p>No basic improvements identified.</p>";
        resumeResults.innerHTML = `
            <div class="resume-result-card"><h3>Preliminary Content Score</h3>
                <div class="resume-score">${escapeHTML(a.resume_score)}/100</div>
                <p>${escapeHTML(a.word_count)} words extracted</p>
                <small>This is a basic content indicator, not a verified ATS score.</small></div>
            <div class="resume-result-card"><h3>Skills Detected</h3><div class="resume-skill-list">${skills}</div></div>
            <div class="resume-result-card"><h3>Resume Sections</h3><ul>${sections}</ul></div>
            <div class="resume-result-card"><h3>Improvement Suggestions</h3>${suggestions}</div>`;
        aiReviewResult.textContent = data.ai_review || "No AI review was returned.";
        aiReviewResult.style.display = "block";
        aiReviewResult.innerHTML = `<h3>AI Resume Review</h3><div style="white-space:pre-wrap;margin-top:12px;">${escapeHTML(data.ai_review || "No AI review returned.")}</div>`;
        const extractedSkills = Array.isArray(a.skills_found) ? a.skills_found : [];
        if (extractedSkills.length) {
            const skillsInput = document.getElementById("preferredSkills");
            if (skillsInput) {
                skillsInput.value = extractedSkills.join(", ");
                localStorage.setItem("jobhunt_preferred_skills", skillsInput.value);
            }
            resumeStatus.textContent = "Resume analyzed. Searching jobs using your extracted skills...";
            await fetchJobs();
        } else {
            resumeStatus.textContent = data.ai_available
                ? "Resume analysis completed. No recognized skills were extracted for job matching."
                : "Basic analysis completed; check Ollama is running for AI feedback.";
        }
    } catch (error) {
        resumeStatus.textContent = error.message;
    } finally {
        analyzeResumeBtn.disabled = false;
        analyzeResumeBtn.textContent = "Analyze My Resume";
    }
});

(async function init() {
    updateStats();
    await loadApprovals();
    await handleApprovalLink();

    // Load the tracker and job feed independently. A tracker/API error
    // must not prevent the dashboard from attempting job discovery.
    try {
        await loadApplications();
    } catch (error) {
        console.warn("Application tracker could not be loaded:", error);
        document.getElementById("trackerList").innerHTML =
            '<p class="muted">Tracker unavailable. Check that the JOBHUNT AI backend is running.</p>';
    }

    await fetchJobs();
})();


async function loadApprovals() {
    const root = document.getElementById("approvalList");
    if (!root) return;
    try {
        const response = await fetch(`${API_BASE}/approvals`);
        if (!response.ok) throw new Error("Approval service unavailable.");
        const data = await response.json();
        const requests = data.requests || [];
        const pending = requests.filter(x => x.status === "Pending").length;
        document.getElementById("pendingApprovalCount").textContent = `${pending} pending`;
        root.innerHTML = requests.length ? requests.map(item => `
            <article class="approval-card">
                <div class="approval-card-head">
                    <div><h3>${escapeHTML(item.job_title)}</h3>
                    <p>${escapeHTML(item.action)} · ${escapeHTML(item.company || "Company not specified")}</p></div>
                    <span class="approval-status ${escapeHTML(item.status.toLowerCase())}">${escapeHTML(item.status)}</span>
                </div>
                <p>${escapeHTML(item.details)}</p>
                <small>Email notification: ${escapeHTML(item.notification_status)} · Expires: ${escapeHTML(new Date(item.expires_at).toLocaleString())}</small>
            </article>`).join("") : '<p class="muted">No approval requests yet. Use “Request application approval” on a job to create one.</p>';
    } catch (error) {
        root.innerHTML = `<p class="muted">${escapeHTML(error.message)}</p>`;
    }
}

async function handleApprovalLink() {
    const token = new URLSearchParams(location.hash.slice(1)).get("approval");
    const notice = document.getElementById("approvalNotice");
    if (!token || !notice) return;
    notice.innerHTML = `
        <div class="approval-confirm">
            <h3>Confirm this exact external action</h3>
            <p>Approval records your decision only. It does not submit the application.</p>
            <div class="approval-confirm-actions">
                <button id="approveThisRequest" class="primary-btn">Approve</button>
                <button id="rejectThisRequest" class="secondary-btn">Reject</button>
            </div>
        </div>`;
    async function decide(decision) {
        document.querySelectorAll("#approvalNotice button").forEach(b => b.disabled = true);
        try {
            const response = await fetch(`${API_BASE}/approvals/resolve`, {
                method: "POST", headers: {"Content-Type":"application/json"},
                body: JSON.stringify({token, decision})
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Could not record decision.");
            notice.innerHTML = `<p class="success-message">${escapeHTML(result.message)} Status: ${escapeHTML(result.status)}.</p>`;
            history.replaceState({}, "", location.pathname + location.search);
            await loadApprovals();
        } catch (error) {
            notice.innerHTML = `<p class="error-message">${escapeHTML(error.message)}</p>`;
        }
    }
    document.getElementById("approveThisRequest").addEventListener("click", () => decide("Approved"));
    document.getElementById("rejectThisRequest").addEventListener("click", () => decide("Rejected"));
}


const prepBtn=document.getElementById("prepareApplicationBtn");
prepBtn?.addEventListener("click",async()=>{
 const status=document.getElementById("applicationAssistantStatus"),out=document.getElementById("applicationAssistantResults");
 const profile={full_name:document.getElementById("appFullName").value.trim(),email:document.getElementById("appEmail").value.trim(),phone:document.getElementById("appPhone").value.trim(),city:document.getElementById("appCity").value.trim(),country:document.getElementById("appCountry").value.trim(),linkedin:document.getElementById("appLinkedIn").value.trim(),portfolio:document.getElementById("appPortfolio").value.trim()};
 const url=document.getElementById("applicationUrl").value.trim();
 if(!url||(!profile.full_name&&!profile.email&&!profile.phone)){status.textContent="Enter the application URL and at least your name, email or phone.";return;}
 prepBtn.disabled=true;status.textContent="Opening the application page...";
 try{const r=await fetch(API_BASE+"/application-assistant/prepare",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({url,profile})});const d=await r.json();if(!r.ok)throw new Error(d.detail||"Could not prepare form.");status.textContent=d.message;out.innerHTML="<div class='resume-result-card'><h3>"+escapeHTML(d.title)+"</h3><p>"+d.filled_count+" fields filled · "+d.skipped_count+" need manual review.</p><p>Review the visible browser. Complete uploads and screening questions yourself, then submit manually.</p></div>";}
 catch(e){status.textContent=e.message;}finally{prepBtn.disabled=false;}
});
document.getElementById("closeApplicationBrowserBtn")?.addEventListener("click",async()=>{const s=document.getElementById("applicationAssistantStatus");try{const r=await fetch(API_BASE+"/application-assistant/close",{method:"POST"});if(!r.ok)throw new Error("Unable to close browser.");s.textContent="Application browser closed.";}catch(e){s.textContent=e.message;}});
