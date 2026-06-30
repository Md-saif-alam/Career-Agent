const API_BASE = '/api';

// Global App State
let token = localStorage.getItem('token') || '';
let currentUserId = localStorage.getItem('userId') || '';
let selectedJobId = null;
let selectedInterviewId = null;
let currentProfile = null;

// Charts instances
let appsChart = null;
let skillsChart = null;

// Init check
window.addEventListener('DOMContentLoaded', () => {
  if (token) {
    showAppScreen();
  } else {
    showAuthScreen();
  }
});

// Screen transitions
function showAuthScreen() {
  document.getElementById('authScreen').classList.remove('hidden');
  document.getElementById('appScreen').classList.add('hidden');
}

function showAppScreen() {
  document.getElementById('authScreen').classList.add('hidden');
  document.getElementById('appScreen').classList.remove('hidden');
  const emailDisplay = document.getElementById('userEmailDisplay');
  if (emailDisplay) {
    emailDisplay.textContent = localStorage.getItem('userEmail') || 'User';
  }
  
  const onboardingCard = document.getElementById('onboardingCard');
  if (onboardingCard) {
    if (localStorage.getItem('onboardingDismissed') === 'true') {
      onboardingCard.classList.add('hidden');
    } else {
      onboardingCard.classList.remove('hidden');
    }
  }

  // Load initial dashboard statistics & user profile
  loadDashboardData();
  loadProfileData();
  loadJobsData();
  loadInterviewsData();
  loadNotifications();
}

function switchAuthTab(type) {
  const loginTab = document.getElementById('loginTab');
  const signupTab = document.getElementById('signupTab');
  const submitBtn = document.getElementById('authSubmitBtn');

  if (type === 'login') {
    loginTab.classList.add('active');
    signupTab.classList.remove('active');
    submitBtn.textContent = 'Sign In';
    submitBtn.dataset.mode = 'login';
  } else {
    loginTab.classList.remove('active');
    signupTab.classList.add('active');
    submitBtn.textContent = 'Register';
    submitBtn.dataset.mode = 'signup';
  }
}

// Authentication Handlers
async function handleAuthSubmit(e) {
  e.preventDefault();
  const email = document.getElementById('authEmail').value;
  const password = document.getElementById('authPassword').value;
  const mode = document.getElementById('authSubmitBtn').dataset.mode || 'login';

  const url = mode === 'signup' ? `${API_BASE}/auth/register` : `${API_BASE}/auth/login`;

  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password })
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.message || 'Authentication failed');

    // Save tokens
    token = data.token;
    currentUserId = data.user.id;
    localStorage.setItem('token', token);
    localStorage.setItem('userId', currentUserId);
    localStorage.setItem('userEmail', data.user.email);

    showAppScreen();
  } catch (error) {
    alert(error.message);
  }
}

function handleLogout() {
  token = '';
  currentUserId = '';
  selectedJobId = null;
  selectedInterviewId = null;
  currentProfile = null;
  localStorage.clear();

  // Clear UI elements to default placeholders to prevent stale data display
  const jobDetailPanel = document.getElementById('jobDetailPanel');
  if (jobDetailPanel) {
    jobDetailPanel.innerHTML = `<p class="placeholder-text text-center">Select a job from the list to view match explanation, generate cover letter, and auto-apply.</p>`;
  }
  const interviewPrepPanel = document.getElementById('interviewPrepPanel');
  if (interviewPrepPanel) {
    interviewPrepPanel.innerHTML = `<p class="placeholder-text text-center">Select a scheduled interview to load technical preparation materials, practice questions, and HR criteria.</p>`;
  }
  const logsContainer = document.getElementById('logsContainer');
  if (logsContainer) {
    logsContainer.innerHTML = `<p class="placeholder-text">No active job applications tracked. Run an "Autonomous Job Hunt" to populate.</p>`;
  }
  const pendingQueueContainer = document.getElementById('pendingQueueContainer');
  if (pendingQueueContainer) {
    pendingQueueContainer.innerHTML = `<p class="placeholder-text">No applications waiting for approval. Run Autopilot to populate this queue.</p>`;
  }
  const recentMatchesList = document.getElementById('recentMatchesList');
  if (recentMatchesList) {
    recentMatchesList.innerHTML = `<p class="placeholder-text" style="padding: 10px;">No matches found yet. Run an "Autonomous Job Hunt" to find job matches.</p>`;
  }
  const upcomingInterviewsList = document.getElementById('upcomingInterviewsList');
  if (upcomingInterviewsList) {
    upcomingInterviewsList.innerHTML = `<p class="placeholder-text">No upcoming rounds scheduled.</p>`;
  }
  const jobsListContainer = document.getElementById('jobsListContainer');
  if (jobsListContainer) {
    jobsListContainer.innerHTML = `<p class="placeholder-text">Click "Autonomous Job Hunt" to initiate multi-agent search.</p>`;
  }
  const chatMessages = document.getElementById('chatMessages');
  if (chatMessages) {
    chatMessages.innerHTML = `
      <div class="message system">
        <i class="fa-solid fa-robot"></i>
        <div class="message-text">
          Hello! I am your Supervisor Career Coach Agent. I can help you search jobs, build custom resumes, evaluate skills, or draft cover letters. What would you like to achieve today?
        </div>
      </div>
    `;
  }

  showAuthScreen();
}

// Tab Switching
function switchTab(tabId) {
  const sections = document.querySelectorAll('.content-section');
  sections.forEach(s => s.classList.add('hidden'));

  const navItems = document.querySelectorAll('.nav-item');
  navItems.forEach(item => item.classList.remove('active'));

  document.getElementById(`${tabId}Tab`).classList.remove('hidden');
  
  // Highlight active nav item
  const currentNav = Array.from(navItems).find(n => n.textContent.trim().toLowerCase().includes(tabId.toLowerCase()));
  if (currentNav) currentNav.classList.add('active');

  // Trigger content-specific refreshes
  if (tabId === 'dashboard') {
    loadDashboardData();
  } else if (tabId === 'resume') {
    loadProfileData();
  } else if (tabId === 'jobs') {
    loadJobsData();
  } else if (tabId === 'interviews') {
    loadInterviewsData();
  }
}

// REST helper headers
function getHeaders() {
  return {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  };
}

// ----------------------------------------------------
// DASHBOARD VIEW
// ----------------------------------------------------
async function loadDashboardData() {
  try {
    const res = await fetch(`${API_BASE}/agent/dashboard/analytics`, { headers: getHeaders() });
    if (!res.ok) throw new Error('Failed to load dashboard metrics');
    const data = await res.json();

    // 1. Render ATS score gauge
    updateATSGauge(data.atsScore || 0);

    // 2. Render Charts
    renderCharts(data.applications, data.skills, data.interviewsCount);

    // 3. Render Logs
    loadActivityLogs();

    // 4. Render pending approvals
    loadPendingQueue();

    // 5. Render recent job matches
    loadRecentMatches();
  } catch (error) {
    console.error(error);
  }
}

function updateATSGauge(score) {
  const gaugeVal = document.getElementById('gaugeVal');
  const meter = document.getElementById('gaugeMeter');
  const largeGaugeVal = document.getElementById('largeGaugeVal');
  const largeMeter = document.getElementById('largeGaugeMeter');
  
  if (gaugeVal && meter) {
    gaugeVal.textContent = score;
    const offset = 263.89 - (score / 100) * 263.89;
    meter.style.strokeDashoffset = offset;
  }
  
  if (largeGaugeVal && largeMeter) {
    largeGaugeVal.textContent = score;
    const largeOffset = 251.2 - (score / 100) * 251.2;
    largeMeter.style.strokeDashoffset = largeOffset;
  }

  // Update rating text & badges dynamically based on the score
  const quickBadge = document.getElementById('quickATSBadge');
  const largeBadge = document.getElementById('largeATSBadge');

  let badgeText = '';
  let badgeIcon = '';
  let largeStyle = {};

  if (score >= 80) {
    badgeText = 'Excellent';
    badgeIcon = '<i class="fa-solid fa-crown"></i>';
    largeStyle = {
      background: 'rgba(16, 185, 129, 0.1)',
      color: 'var(--success)'
    };
  } else if (score >= 60) {
    badgeText = 'Good';
    badgeIcon = '<i class="fa-solid fa-thumbs-up"></i>';
    largeStyle = {
      background: 'rgba(14, 165, 233, 0.1)',
      color: 'var(--secondary)'
    };
  } else {
    badgeText = 'Needs Improvement';
    badgeIcon = '<i class="fa-solid fa-triangle-exclamation"></i>';
    largeStyle = {
      background: 'rgba(244, 63, 94, 0.1)',
      color: 'var(--danger)'
    };
  }

  if (quickBadge) {
    quickBadge.innerHTML = `${badgeIcon} ${badgeText === 'Needs Improvement' ? 'Low' : badgeText} Score`;
  }

  if (largeBadge) {
    largeBadge.innerHTML = `${badgeIcon} ${badgeText}`;
    Object.assign(largeBadge.style, largeStyle);
  }
}

function renderCharts(applications, skills, interviewsCount = 0) {
  // Chart 1: Applications Overview
  const appsCtx = document.getElementById('applicationsChart').getContext('2d');
  if (appsChart) appsChart.destroy();
  
  appsChart = new Chart(appsCtx, {
    type: 'bar',
    data: {
      labels: ['Saved', 'Applying', 'Applied', 'Interview', 'Rejected'],
      datasets: [{
        data: [
          applications.ready_to_apply || 0,
          applications.applying || 0,
          applications.applied || 0,
          interviewsCount || 0,
          applications.failed || 0
        ],
        backgroundColor: [
          '#10b981', // green
          '#f97316', // orange
          '#3b82f6', // blue
          '#8b5cf6', // purple
          '#f43f5e'  // red
        ],
        borderRadius: 8,
        barThickness: 24,
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: { 
          beginAtZero: true, 
          grid: { color: '#f1f5f9' }, 
          ticks: { color: '#64748b', font: { family: 'Outfit', size: 11 } } 
        },
        x: { 
          grid: { display: false }, 
          ticks: { color: '#64748b', font: { family: 'Outfit', size: 11 } } 
        }
      },
      plugins: { 
        legend: { display: false } 
      }
    }
  });
}

async function loadActivityLogs() {
  const container = document.getElementById('logsContainer');
  if (!container) return;
  try {
    // We can fetch profile update date or log schema (if we had AgentLog list)
    // Let's create/fetch logs from a profile-specific API or fetch AgentLogs
    const res = await fetch(`${API_BASE}/jobs`, { headers: getHeaders() });
    const jobs = await res.json();
    
    if (jobs.length === 0) {
      container.innerHTML = `<p class="placeholder-text">No active job applications tracked. Run an "Autonomous Job Hunt" to populate.</p>`;
      return;
    }

    container.innerHTML = jobs.slice(0, 5).map(j => `
      <div class="log-item">
        <span class="log-name">Supervisor Agent</span>
        <span class="log-action">Matched, ranked & calculated ATS score for ${j.title} at ${j.company} (Score: ${j.atsScore}%)</span>
        <span class="log-time">${new Date(j.createdAt).toLocaleTimeString()}</span>
      </div>
    `).join('');
  } catch (error) {
    console.error(error);
  }
}

// ----------------------------------------------------
// RESUME & ATS VIEW
// ----------------------------------------------------
async function loadProfileData() {
  try {
    const res = await fetch(`${API_BASE}/profile`, { headers: getHeaders() });
    if (!res.ok) throw new Error('Failed to fetch profile details');
    const profile = await res.json();
    currentProfile = profile;

    // Fill form fields
    document.getElementById('profileName').value = profile.personalInfo?.name || localStorage.getItem('userEmail')?.split('@')[0] || '';
    document.getElementById('profileTitle').value = profile.personalInfo?.title || '';
    document.getElementById('profilePhone').value = profile.personalInfo?.phone || '';
    document.getElementById('profileEmail').value = profile.personalInfo?.email || '';
    document.getElementById('profileLocation').value = profile.personalInfo?.location || '';
    document.getElementById('profileSkills').value = (profile.skills || []).join(', ');

    // Update sidebar & header profile names dynamically
    const displayName = profile.personalInfo?.name || localStorage.getItem('userEmail')?.split('@')[0] || 'Candidate';
    document.getElementById('userProfileName').textContent = displayName;
    const welcomeH1 = document.querySelector('.welcome-text h1');
    if (welcomeH1) welcomeH1.textContent = `Hey ${displayName.split(' ')[0]}! 👋`;

    // Fill ATS suggestions
    const suggestionsList = document.getElementById('atsSuggestionsList');
    if (profile.atsSuggestions && profile.atsSuggestions.length > 0) {
      suggestionsList.innerHTML = profile.atsSuggestions.map(s => `<li>${s}</li>`).join('');
    } else {
      suggestionsList.innerHTML = `<li class="placeholder-text">Please upload or optimize your resume to generate optimization suggestions.</li>`;
    }
    
    // Fill skill progress in Dashboard dynamically
    loadSkillProgress(profile);
  } catch (error) {
    console.error(error);
  }
}

async function handleResumeUpload(e) {
  const file = e.target.files[0];
  if (!file) return;

  const statusDiv = document.getElementById('uploadStatus');
  statusDiv.innerHTML = '<span class="placeholder-text"><i class="fa-solid fa-spinner fa-spin"></i> Parsing resume using pdf-parse/mammoth...</span>';

  const formData = new FormData();
  formData.append('resume', file);

  try {
    const res = await fetch(`${API_BASE}/profile/upload-resume`, {
      method: 'POST',
      headers: { 'Authorization': `Bearer ${token}` },
      body: formData
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.message || 'Failed to parse resume');

    statusDiv.innerHTML = '<span style="color:var(--secondary)"><i class="fa-regular fa-circle-check"></i> Parse complete! Structured profile updated.</span>';
    loadProfileData();
  } catch (error) {
    statusDiv.innerHTML = `<span style="color:var(--danger)">Upload Error: ${error.message}</span>`;
  }
}

async function saveProfileChanges() {
  const skillsArray = document.getElementById('profileSkills').value.split(',').map(s => s.trim()).filter(Boolean);
  const updatedData = {
    personalInfo: {
      name: document.getElementById('profileName').value,
      title: document.getElementById('profileTitle').value,
      phone: document.getElementById('profilePhone').value,
      email: document.getElementById('profileEmail').value,
      location: document.getElementById('profileLocation').value
    },
    skills: skillsArray
  };

  try {
    const res = await fetch(`${API_BASE}/profile`, {
      method: 'PUT',
      headers: getHeaders(),
      body: JSON.stringify(updatedData)
    });

    if (!res.ok) throw new Error('Failed to save profile changes');
    alert('Profile saved successfully.');
    loadProfileData();
  } catch (error) {
    alert(error.message);
  }
}

async function triggerResumeOptimization() {
  const statusDiv = document.getElementById('uploadStatus');
  statusDiv.innerHTML = '<span class="placeholder-text"><i class="fa-solid fa-spinner fa-spin"></i> Rewriting project statements & inserting ATS keywords...</span>';

  try {
    const res = await fetch(`${API_BASE}/agent/resume/optimize`, {
      method: 'POST',
      headers: getHeaders()
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.message || 'Optimization failed');

    statusDiv.innerHTML = '<span style="color:var(--secondary)"><i class="fa-regular fa-circle-check"></i> Resume optimized! Layout rewritten.</span>';
    loadProfileData();
  } catch (error) {
    statusDiv.innerHTML = `<span style="color:var(--danger)">Optimization Error: ${error.message}</span>`;
  }
}

function downloadResumePDF() {
  window.open(`${API_BASE}/agent/resume/download?token=${token}`, '_blank');
}

// ----------------------------------------------------
// JOB MATCHES VIEW
// ----------------------------------------------------
async function loadJobsData() {
  const container = document.getElementById('jobsListContainer');
  try {
    const res = await fetch(`${API_BASE}/jobs`, { headers: getHeaders() });
    const jobs = await res.json();

    if (jobs.length === 0) {
      container.innerHTML = `<p class="placeholder-text">Click "Autonomous Job Hunt" to initiate multi-agent search.</p>`;
      return;
    }

    container.innerHTML = jobs.map(j => `
      <div class="job-card" id="jobCard_${j._id}" onclick="selectJob('${j._id}')">
        <div class="job-card-header">
          <div>
            <div class="job-title">${j.title}</div>
            <div class="job-company">${j.company}</div>
          </div>
          <span class="match-badge">${j.aiRating}% Match</span>
        </div>
        <div class="job-meta-row">
          <span class="job-meta">${j.location}</span>
          <span class="job-meta">${j.remoteStatus}</span>
          <span class="job-meta">${j.salary || 'Salary N/A'}</span>
        </div>
      </div>
    `).join('');

    // Pre-select first job if none selected
    if (jobs.length > 0 && !selectedJobId) {
      selectJob(jobs[0]._id);
    }
  } catch (error) {
    console.error(error);
  }
}

async function triggerJobSearch() {
  const container = document.getElementById('jobsListContainer');
  container.innerHTML = `
    <div style="text-align:center; padding: 40px 0;">
      <i class="fa-solid fa-compass fa-spin" style="font-size:32px; color:var(--primary); margin-bottom:10px;"></i>
      <p class="placeholder-text">Supervisor routing Job Search Planner Agent to plan keyword strategy & Job Search Agent to look up listings...</p>
    </div>
  `;

  try {
    const res = await fetch(`${API_BASE}/jobs/search`, {
      method: 'POST',
      headers: getHeaders()
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.message || 'Search execution failed');

    loadJobsData();
  } catch (error) {
    alert(error.message);
    loadJobsData();
  }
}

async function selectJob(id) {
  selectedJobId = id;
  
  // Highlight active card
  document.querySelectorAll('.job-card').forEach(c => c.classList.remove('active'));
  const card = document.getElementById(`jobCard_${id}`);
  if (card) card.classList.add('active');

  const panel = document.getElementById('jobDetailPanel');
  panel.innerHTML = `<p class="placeholder-text text-center"><i class="fa-solid fa-spinner fa-spin"></i> Retrieving job info...</p>`;

  try {
    const res = await fetch(`${API_BASE}/jobs/${id}`, { headers: getHeaders() });
    const job = await res.json();

    // Check if application already exists for this job
    const appRes = await fetch(`${API_BASE}/applications`, { headers: getHeaders() });
    const apps = await appRes.json();
    const existingApp = apps.find(a => a.jobId && a.jobId._id === id);

    let statusHtml = '';
    if (existingApp) {
      statusHtml = `
        <div style="background:rgba(16, 185, 129, 0.1); border: 1px solid var(--secondary); padding: 12px; border-radius: 8px; margin-bottom: 20px;">
          <span style="color:var(--secondary); font-weight:600;"><i class="fa-solid fa-circle-check"></i> Application Tracked: ${existingApp.status.toUpperCase()}</span>
          <p style="font-size:12px; color:var(--text-muted); margin-top:5px;">Timeline: ${existingApp.timeline?.map(t => t.status).join(' → ')}</p>
        </div>
      `;
    }

    panel.innerHTML = `
      <div class="job-details-header">
        <h2>${job.title}</h2>
        <h3>${job.company}  |  ${job.location} (${job.remoteStatus})</h3>
        
        <div style="display:flex; gap: 10px; margin-bottom: 15px;">
          <span class="match-badge" style="font-size:13px; padding: 4px 12px;">AI Match: ${job.aiRating}%</span>
          <span class="match-badge" style="font-size:13px; padding: 4px 12px; background:rgba(99, 102, 241, 0.15); color:#818cf8; border-color:rgba(99, 102, 241, 0.3)">ATS Score: ${job.atsScore}%</span>
        </div>
        
        ${statusHtml}

        <div style="background:rgba(255,255,255,0.02); padding: 12px; border-radius: 8px; border-left: 3px solid var(--primary); margin-top:15px;">
          <strong>Match Reasoning:</strong>
          <p style="font-size:13px; color:var(--text-muted); margin-top: 5px;">${job.rankingReason || 'Calculated match parameters look promising.'}</p>
        </div>
      </div>

      <div class="job-details-body">
        <strong>Required Stack:</strong>
        <p style="margin-bottom: 15px;">${(job.skillsRequired || []).join(', ') || 'General Technologies'}</p>

        <strong>Job Description:</strong>
        <p>${job.description.replace(/\n/g, '<br/>')}</p>
      </div>

      <div class="job-apply-section">
        <div class="action-buttons-row">
          <button class="primary-btn pulse" onclick="triggerAutoApply('${job._id}')"><i class="fa-solid fa-bolt"></i> Auto-Apply (Playwright Automation)</button>
          <button class="secondary-btn" onclick="trackManualApplication('${job._id}')"><i class="fa-solid fa-list-check"></i> Mark Applied (Manual)</button>
        </div>
      </div>
    `;
  } catch (error) {
    panel.innerHTML = `<p class="placeholder-text text-center" style="color:var(--danger)">Error loading details: ${error.message}</p>`;
  }
}

async function triggerAutoApply(jobId) {
  const panel = document.getElementById('jobDetailPanel');
  const originalHtml = panel.innerHTML;
  
  panel.innerHTML = `
    <div style="text-align:center; padding: 50px 0;">
      <i class="fa-solid fa-terminal fa-spin" style="font-size:36px; color:var(--primary); margin-bottom:15px;"></i>
      <h3>Launching Autopilot Multi-Agent Flow...</h3>
      <p style="color:var(--text-muted); font-size:13px; max-width:400px; margin: 10px auto;">
        1. Decision Agent evaluates fit<br/>
        2. Cover Letter Agent writes customized document<br/>
        3. Playwright fills application web forms in the background
      </p>
    </div>
  `;

  try {
    const res = await fetch(`${API_BASE}/applications/auto-apply`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ jobId })
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.message || 'Auto apply failed');

    if (data.action === 'skip') {
      alert(`Agent skipped application: ${data.reason}`);
      panel.innerHTML = originalHtml;
      return;
    }

    panel.innerHTML = `
      <div style="text-align:center; padding: 40px 0; color:var(--secondary)">
        <i class="fa-regular fa-circle-check" style="font-size:42px; margin-bottom:15px;"></i>
        <h2>Automation Success!</h2>
        <p style="color:var(--text-main); font-size:14px; margin-top:10px;">${data.message}</p>
        
        <div style="background:rgba(15,23,42,0.4); text-align:left; border-radius:8px; padding:15px; margin-top:20px; font-size:12px; max-height:200px; overflow-y:auto;">
          <strong>Generated Cover Letter:</strong>
          <pre style="white-space:pre-wrap; margin-top:10px; font-family:monospace; color:var(--text-muted)">${data.coverLetter}</pre>
        </div>

        <button class="primary-btn" style="margin-top:20px; width:auto;" onclick="selectJob('${jobId}')">Return to Job Details</button>
      </div>
    `;
  } catch (error) {
    alert(error.message);
    panel.innerHTML = originalHtml;
  }
}

async function trackManualApplication(jobId) {
  try {
    const res = await fetch(`${API_BASE}/applications`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ jobId, status: 'applied', notes: 'Manually marked as applied.' })
    });

    if (!res.ok) throw new Error('Failed to save manual application tracking.');
    alert('Application status tracked successfully.');
    selectJob(jobId);
  } catch (error) {
    alert(error.message);
  }
}

// ----------------------------------------------------
// INTERVIEWS VIEW
// ----------------------------------------------------
async function loadInterviewsData() {
  // Populate Job selector dropdown
  try {
    const jobSelect = document.getElementById('interviewJobSelect');
    const jobsRes = await fetch(`${API_BASE}/jobs`, { headers: getHeaders() });
    const jobs = await jobsRes.json();
    jobSelect.innerHTML = jobs.map(j => `<option value="${j._id}">${j.company} - ${j.title}</option>`).join('');

    // Load upcoming list
    const res = await fetch(`${API_BASE}/interviews`, { headers: getHeaders() });
    const interviews = await res.json();
    const listContainer = document.getElementById('upcomingInterviewsList');

    if (interviews.length === 0) {
      listContainer.innerHTML = `<p class="placeholder-text">No upcoming rounds scheduled.</p>`;
      return;
    }

    listContainer.innerHTML = interviews.map(i => `
      <div class="interview-card" id="intCard_${i._id}" onclick="selectInterview('${i._id}')">
        <div style="font-weight:600;">${i.title}</div>
        <div style="font-size:13px; color:var(--text-muted); margin-top:2px;">${i.jobId?.company || 'Company'} - ${i.jobId?.title || 'Role'}</div>
        <div style="font-size:11px; color:var(--primary); margin-top:5px;"><i class="fa-regular fa-clock"></i> ${new Date(i.date).toLocaleString()}</div>
      </div>
    `).join('');

    if (interviews.length > 0 && !selectedInterviewId) {
      selectInterview(interviews[0]._id);
    }
  } catch (error) {
    console.error(error);
  }
}

async function handleScheduleInterview(e) {
  e.preventDefault();
  const data = {
    jobId: document.getElementById('interviewJobSelect').value,
    title: document.getElementById('interviewTitle').value,
    date: document.getElementById('interviewDate').value,
    location: document.getElementById('interviewLocation').value,
    notes: document.getElementById('interviewNotes').value
  };

  try {
    const res = await fetch(`${API_BASE}/interviews`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });

    if (!res.ok) throw new Error('Failed to schedule interview round');
    alert('Interview scheduled. Automatic 24h reminder notification configured.');
    
    // Clear form
    document.getElementById('interviewTitle').value = '';
    document.getElementById('interviewDate').value = '';
    document.getElementById('interviewLocation').value = '';
    document.getElementById('interviewNotes').value = '';

    loadInterviewsData();
  } catch (error) {
    alert(error.message);
  }
}

async function selectInterview(id) {
  selectedInterviewId = id;
  document.querySelectorAll('.interview-card').forEach(c => c.classList.remove('active'));
  const card = document.getElementById(`intCard_${id}`);
  if (card) card.classList.add('active');

  const panel = document.getElementById('interviewPrepPanel');
  panel.innerHTML = `<p class="placeholder-text text-center"><i class="fa-solid fa-spinner fa-spin"></i> Retrieving interview prep details...</p>`;

  try {
    const res = await fetch(`${API_BASE}/interviews`, { headers: getHeaders() });
    const interviews = await res.json();
    const interview = interviews.find(i => i._id === id);

    let qaList = '';
    if (interview.questions && interview.questions.length > 0) {
      qaList = interview.questions.map(q => `
        <div class="qa-card">
          <div class="qa-question">
            <span class="qa-type-badge ${q.type}">${q.type}</span>
            <span>${q.question}</span>
          </div>
          <div class="qa-answer">
            <strong>Suggested Answer Guidelines:</strong><br/>
            ${q.suggestedAnswer}
          </div>
        </div>
      `).join('');
    } else {
      qaList = `
        <p class="placeholder-text" style="margin-bottom: 15px;">No custom preparation questions generated yet.</p>
        <button class="primary-btn" onclick="generateInterviewQuestions('${id}')"><i class="fa-solid fa-microchip"></i> Generate Custom AI Prep Sheet</button>
      `;
    }

    panel.innerHTML = `
      <div style="border-bottom: 1px solid var(--glass-border); padding-bottom:15px; margin-bottom: 20px;">
        <h2>${interview.title} Preparation</h2>
        <p style="color:var(--text-muted); font-size:13px; margin-top:5px;">
          Job: ${interview.jobId?.title} at ${interview.jobId?.company}<br/>
          Time: ${new Date(interview.date).toLocaleString()}
        </p>
      </div>

      <div>
        <h3 style="margin-bottom: 15px;">Prep Questions & Guidance</h3>
        ${qaList}
      </div>
    `;
  } catch (error) {
    panel.innerHTML = `<p class="placeholder-text text-center" style="color:var(--danger)">Error: ${error.message}</p>`;
  }
}

async function generateInterviewQuestions(id) {
  const panel = document.getElementById('interviewPrepPanel');
  panel.innerHTML = `
    <div style="text-align:center; padding: 50px 0;">
      <i class="fa-solid fa-brain fa-spin" style="font-size:32px; color:var(--primary); margin-bottom:10px;"></i>
      <p class="placeholder-text">Invoking Interview Preparation Agent to crawl profile details, matching job requirements and formulating coding, behavioral, system-design and HR questions...</p>
    </div>
  `;

  try {
    const res = await fetch(`${API_BASE}/interviews/${id}/prepare`, {
      method: 'POST',
      headers: getHeaders()
    });

    if (!res.ok) throw new Error('Prep generation failed');
    selectInterview(id);
  } catch (error) {
    alert(error.message);
    selectInterview(id);
  }
}

// ----------------------------------------------------
// AI COACH CHAT VIEW
// ----------------------------------------------------
function formatMarkdown(text) {
  if (!text) return '';
  
  const parseInlineMarkdown = (str) => {
    return str
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.*?)\*/g, '<em>$1</em>');
  };

  const lines = text.split('\n');
  return lines.map(line => {
    const trimmed = line.trim();
    
    // Headers
    if (trimmed.startsWith('###')) {
      return `<h3 style="margin-top: 15px; margin-bottom: 8px; font-weight: 700; color: #1e1b4b;">${parseInlineMarkdown(trimmed.replace(/^###\s*/, ''))}</h3>`;
    }
    if (trimmed.startsWith('##')) {
      return `<h2 style="margin-top: 18px; margin-bottom: 10px; font-weight: 700; color: #1e1b4b;">${parseInlineMarkdown(trimmed.replace(/^##\s*/, ''))}</h2>`;
    }
    if (trimmed.startsWith('#')) {
      return `<h1 style="margin-top: 22px; margin-bottom: 12px; font-weight: 800; color: #1e1b4b;">${parseInlineMarkdown(trimmed.replace(/^#\s*/, ''))}</h1>`;
    }
    
    // Bullet lists
    if (trimmed.startsWith('* ') || trimmed.startsWith('- ')) {
      const content = trimmed.replace(/^[\*\-]\s*/, '');
      return `<li style="margin-left: 20px; margin-bottom: 6px; list-style-type: disc;">${parseInlineMarkdown(content)}</li>`;
    }
    
    // Numbered lists
    if (/^\d+\.\s+/.test(trimmed)) {
      const content = trimmed.replace(/^\d+\.\s+/, '');
      const number = trimmed.match(/^\d+/)[0];
      return `<div style="margin-left: 10px; margin-bottom: 6px;"><strong>${number}.</strong> ${parseInlineMarkdown(content)}</div>`;
    }
    
    if (trimmed === '') {
      return '<br/>';
    }
    
    return `<p style="margin-bottom: 8px; line-height: 1.5;">${parseInlineMarkdown(trimmed)}</p>`;
  }).join('');
}

// ----------------------------------------------------
// AI COACH CHAT VIEW
// ----------------------------------------------------
async function sendCoachMessage() {
  const input = document.getElementById('chatInputText');
  const query = input.value.trim();
  if (!query) return;

  const chatMessages = document.getElementById('chatMessages');

  // Append user message
  const userMsgHtml = `
    <div class="message user">
      <i class="fa-regular fa-circle-user"></i>
      <div class="message-text">${query}</div>
    </div>
  `;
  chatMessages.insertAdjacentHTML('beforeend', userMsgHtml);
  input.value = '';
  chatMessages.scrollTop = chatMessages.scrollHeight;

  // Append thinking spinner
  const thinkingId = 'thinking_' + Date.now();
  const thinkingHtml = `
    <div class="message system" id="${thinkingId}">
      <i class="fa-solid fa-robot"></i>
      <div class="message-text"><i class="fa-solid fa-ellipsis fa-bounce"></i> Coach planning query...</div>
    </div>
  `;
  chatMessages.insertAdjacentHTML('beforeend', thinkingHtml);
  chatMessages.scrollTop = chatMessages.scrollHeight;

  try {
    // We send directly to our `/supervisor` endpoint for full agent coordination!
    const res = await fetch(`${API_BASE}/agent/supervisor`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ message: query })
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.message || 'Coach connection error');

    // Remove thinking message
    document.getElementById(thinkingId).remove();

    // Parse supervisor output
    let outputText = '';
    if (data.agentCalled && data.agentCalled !== 'career_coach') {
      outputText = `[Supervisor Routing: ${data.agentCalled.toUpperCase()}] ${data.reason}\n\n`;
      if (typeof data.result === 'object') {
        outputText += data.result.message || 'Operation executed successfully by sub-agent. Updates visible in dashboard tabs!';
      } else {
        outputText += data.result;
      }
    } else {
      outputText = data.result || 'Response not received.';
    }

    // Convert markdown to clean HTML
    const formattedText = formatMarkdown(outputText);

    const coachMsgHtml = `
      <div class="message system">
        <i class="fa-solid fa-robot"></i>
        <div class="message-text">${formattedText}</div>
      </div>
    `;
    chatMessages.insertAdjacentHTML('beforeend', coachMsgHtml);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  } catch (error) {
    document.getElementById(thinkingId).remove();
    const errorHtml = `
      <div class="message system">
        <i class="fa-solid fa-robot" style="color:var(--danger)"></i>
        <div class="message-text" style="color:var(--danger)">Error: ${error.message}</div>
      </div>
    `;
    chatMessages.insertAdjacentHTML('beforeend', errorHtml);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }
}

// Autopilot and Human-in-the-Loop helper logic
async function startAutopilotPipeline() {
  const modal = document.getElementById('autopilotModal');
  const progressBar = document.getElementById('autopilotProgressBar');
  const progressText = document.getElementById('autopilotProgressPercentage');
  const modalFooter = document.querySelector('.autopilot-modal-footer');
  
  // Show the modal
  modal.classList.remove('hidden');
  
  // Clear any existing action buttons in footer
  const existingBtn = document.getElementById('autopilotCloseBtn');
  if (existingBtn) existingBtn.remove();
  
  // Initialize/Reset all steps
  const steps = [
    { id: 'step-1', label: '1. Resume Builder Agent', desc: 'Optimizing achievements and projects based on professional standards.' },
    { id: 'step-2', label: '2. ATS Evaluation Agent', desc: 'Scanning your updated profile and scoring key skills compatibility.' },
    { id: 'step-3', label: '3. Job Search Planner Agent', desc: 'Designing search queries and fetching matched opportunities.' },
    { id: 'step-4', label: '4. Job Ranking Agent', desc: 'Scoring and sorting fetched listings relative to your skillset.' },
    { id: 'step-5', label: '5. Application Decision Agent', desc: 'Analyzing job fit parameters and determining optimal role match.' },
    { id: 'step-6', label: '6. Cover Letter Agent', desc: 'Generating a highly-tailored, custom cover letter for the best opening.' }
  ];
  
  steps.forEach((step) => {
    const el = document.getElementById(step.id);
    el.className = 'autopilot-step-item pending';
    el.querySelector('.step-status-icon').innerHTML = '<i class="fa-regular fa-circle"></i>';
  });
  
  progressBar.style.width = '0%';
  progressText.innerText = '0% Completed';
  
  let currentStepIdx = 0;
  let simulatedPercent = 0;
  let apiFinished = false;
  let apiSuccess = false;
  let apiErrorMsg = '';
  
  // Animation / simulation interval
  const totalDuration = 24000; // 24 seconds total simulation
  const intervalTime = 100; // update progress every 100ms
  const stepsCount = steps.length;
  const timePerStep = totalDuration / stepsCount;
  
  // Activate first step
  setActiveStep(0);
  
  function setActiveStep(idx) {
    if (idx >= stepsCount) return;
    const el = document.getElementById(steps[idx].id);
    el.className = 'autopilot-step-item active';
    el.querySelector('.step-status-icon').innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i>';
  }
  
  function setCompletedStep(idx) {
    if (idx >= stepsCount) return;
    const el = document.getElementById(steps[idx].id);
    el.className = 'autopilot-step-item completed';
    el.querySelector('.step-status-icon').innerHTML = '<i class="fa-solid fa-circle-check"></i>';
  }

  function setFailedStep(idx) {
    if (idx >= stepsCount) return;
    const el = document.getElementById(steps[idx].id);
    el.className = 'autopilot-step-item failed';
    el.querySelector('.step-status-icon').innerHTML = '<i class="fa-solid fa-circle-xmark"></i>';
  }

  const timer = setInterval(() => {
    if (apiFinished) {
      clearInterval(timer);
      if (apiSuccess) {
        // Smoothly fast forward to 100%
        progressBar.style.width = '100%';
        progressText.innerText = '100% Completed';
        
        // Mark all remaining steps completed
        for (let i = currentStepIdx; i < stepsCount; i++) {
          setCompletedStep(i);
        }
        
        // Add a success text and auto-dismiss
        setTimeout(() => {
          modal.classList.add('hidden');
          loadDashboardData();
        }, 1500);
      } else {
        // Mark current step as failed
        setFailedStep(currentStepIdx);
        // Show close button
        const closeBtn = document.createElement('button');
        closeBtn.id = 'autopilotCloseBtn';
        closeBtn.className = 'primary-btn';
        closeBtn.style.marginTop = '15px';
        closeBtn.innerHTML = 'Close & View Details';
        closeBtn.onclick = () => {
          modal.classList.add('hidden');
          alert(`Autopilot Pipeline failed:\n${apiErrorMsg}`);
          loadDashboardData();
        };
        modalFooter.appendChild(closeBtn);
      }
      return;
    }
    
    // Increment simulated percentage
    if (simulatedPercent < 95) {
      simulatedPercent += (95 / (totalDuration / intervalTime));
      progressBar.style.width = `${Math.min(95, Math.round(simulatedPercent))}%`;
      progressText.innerText = `${Math.min(95, Math.round(simulatedPercent))}% Completed`;
    }
    
    // Calculate which step we should be on based on time elapsed
    const elapsed = (simulatedPercent / 95) * totalDuration;
    const expectedStepIdx = Math.floor(elapsed / timePerStep);
    
    if (expectedStepIdx > currentStepIdx && expectedStepIdx < stepsCount) {
      // Complete previous step
      setCompletedStep(currentStepIdx);
      // Activate new step
      currentStepIdx = expectedStepIdx;
      setActiveStep(currentStepIdx);
    }
  }, intervalTime);
  
  // Make the actual API call
  try {
    const res = await fetch(`${API_BASE}/applications/autopilot/run`, {
      method: 'POST',
      headers: getHeaders()
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.message || 'Autopilot pipeline execution failed');

    apiSuccess = true;
  } catch (error) {
    apiSuccess = false;
    apiErrorMsg = error.message;
  } finally {
    apiFinished = true;
  }
}

async function loadPendingQueue() {
  const container = document.getElementById('pendingQueueContainer');
  try {
    const res = await fetch(`${API_BASE}/applications`, { headers: getHeaders() });
    const apps = await res.json();

    const pending = apps.filter(a => a.status === 'pending_approval');

    if (pending.length === 0) {
      container.innerHTML = `<p class="placeholder-text">No applications waiting for approval. Run Autopilot to populate this queue.</p>`;
      return;
    }

    container.innerHTML = pending.map(a => `
      <div style="background:rgba(255,255,255,0.02); border: 1px solid var(--glass-border); border-radius: 8px; padding: 12px; font-size: 13.5px; display: flex; flex-direction: column; gap: 8px;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <strong>${a.jobId?.title || 'Role'}</strong>
          <span style="color:var(--primary); font-size:12px; font-weight:600;">Pending Review</span>
        </div>
        <div style="color:var(--text-muted); font-size:12.5px;">${a.jobId?.company || 'Company'}  |  ${a.jobId?.location || 'Location'}</div>
        <div style="background:rgba(15,23,42,0.3); padding: 8px; border-radius: 6px; font-family: monospace; font-size: 11px; max-height: 80px; overflow-y: auto; color:var(--text-muted);">
          ${a.coverLetterText || 'Drafting cover letter...'}
        </div>
        <div style="display:flex; gap:10px; margin-top: 5px;">
          <button class="primary-btn" style="padding: 6px 12px; font-size: 12px; width:auto;" onclick="approvePendingApplication('${a._id}')"><i class="fa-solid fa-check"></i> Approve & Apply</button>
          <button class="secondary-btn" style="padding: 6px 12px; font-size: 12px; width:auto; border-color:var(--danger); color:var(--danger);" onclick="skipPendingApplication('${a._id}')"><i class="fa-solid fa-xmark"></i> Skip</button>
        </div>
      </div>
    `).join('');
  } catch (error) {
    console.error('Error loading pending queue:', error);
  }
}

async function approvePendingApplication(appId) {
  if (!confirm('Are you sure you want to approve this application and start Playwright form auto-filling?')) return;

  try {
    const res = await fetch(`${API_BASE}/applications/${appId}/approve`, {
      method: 'POST',
      headers: getHeaders()
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.message || 'Approval failed');

    alert(data.message);
    loadDashboardData();
  } catch (error) {
    alert(error.message);
  }
}

async function skipPendingApplication(appId) {
  if (!confirm('Are you sure you want to skip this job opportunity?')) return;

  try {
    const res = await fetch(`${API_BASE}/applications/${appId}/status`, {
      method: 'PUT',
      headers: getHeaders(),
      body: JSON.stringify({ status: 'failed', description: 'Application skipped by user review.' })
    });

    if (!res.ok) throw new Error('Failed to update status');

    alert('Opportunity skipped.');
    loadDashboardData();
  } catch (error) {
    alert(error.message);
  }
}

function dismissOnboarding() {
  localStorage.setItem('onboardingDismissed', 'true');
  document.getElementById('onboardingCard').classList.add('hidden');
}

// ----------------------------------------------------
// NOTIFICATIONS CONTROLLERS
// ----------------------------------------------------
function toggleNotificationDropdown(event) {
  event.stopPropagation();
  const dropdown = document.getElementById('notificationDropdown');
  dropdown.classList.toggle('hidden');
  if (!dropdown.classList.contains('hidden')) {
    loadNotifications();
  }
}

async function loadNotifications() {
  if (!token) return;
  try {
    const res = await fetch(`${API_BASE}/notifications`, { headers: getHeaders() });
    if (!res.ok) throw new Error('Failed to fetch notifications');
    const notifications = await res.json();
    
    // Count unread
    const unread = notifications.filter(n => !n.readStatus);
    const badge = document.getElementById('notificationBadge');
    if (unread.length > 0) {
      badge.textContent = unread.length;
      badge.style.display = 'flex';
    } else {
      badge.style.display = 'none';
    }

    const list = document.getElementById('notificationItemsList');
    if (notifications.length === 0) {
      list.innerHTML = `<p class="placeholder-text" style="padding: 15px; margin:0;">No notifications yet.</p>`;
      return;
    }

    list.innerHTML = notifications.map(n => `
      <div class="notification-dropdown-item ${n.readStatus ? '' : 'unread'}">
        <span class="notification-title">${escapeHTML(n.title)}</span>
        <span class="notification-desc">${escapeHTML(n.description)}</span>
        <span class="notification-time">${new Date(n.sentAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
      </div>
    `).join('');
  } catch (error) {
    console.error('Error loading notifications:', error);
  }
}

async function markAllNotificationsRead(event) {
  if (event) event.stopPropagation();
  try {
    const res = await fetch(`${API_BASE}/notifications/mark-read`, {
      method: 'PUT',
      headers: getHeaders()
    });
    if (!res.ok) throw new Error('Failed to mark notifications read');
    loadNotifications();
  } catch (error) {
    console.error(error);
  }
}

// Close dropdown on clicking outside
document.addEventListener('click', () => {
  const dropdown = document.getElementById('notificationDropdown');
  if (dropdown && !dropdown.classList.contains('hidden')) {
    dropdown.classList.add('hidden');
  }
});

function escapeHTML(str) {
  if (!str) return '';
  return str.replace(/[&<>'"]/g, 
    tag => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      "'": '&#39;',
      '"': '&quot;'
    }[tag] || tag)
  );
}

async function loadRecentMatches() {
  const container = document.getElementById('recentMatchesList');
  if (!container) return;

  try {
    const res = await fetch(`${API_BASE}/jobs`, { headers: getHeaders() });
    if (!res.ok) throw new Error('Failed to load recent matches');
    const jobs = await res.json();

    if (jobs.length === 0) {
      container.innerHTML = `<p class="placeholder-text" style="padding: 10px;">No matches found yet. Run an "Autonomous Job Hunt" to find job matches.</p>`;
      return;
    }

    container.innerHTML = jobs.slice(0, 1).map(j => {
      const timeDiff = Date.now() - new Date(j.createdAt).getTime();
      let timeText = 'Just now';
      if (timeDiff > 3600000 * 24) {
        timeText = `${Math.floor(timeDiff / (3600000 * 24))}d ago`;
      } else if (timeDiff > 3600000) {
        timeText = `${Math.floor(timeDiff / 3600000)}h ago`;
      } else if (timeDiff > 60000) {
        timeText = `${Math.floor(timeDiff / 60000)}m ago`;
      }

      let iconClass = 'fa-solid fa-briefcase';
      const titleLower = j.title.toLowerCase();
      if (titleLower.includes('react')) iconClass = 'fa-brands fa-react';
      else if (titleLower.includes('node')) iconClass = 'fa-brands fa-node-js';
      else if (titleLower.includes('python')) iconClass = 'fa-brands fa-python';
      else if (titleLower.includes('javascript') || titleLower.includes('js')) iconClass = 'fa-brands fa-js';

      return `
        <div class="recent-match-item" onclick="switchTab('jobs'); selectJob('${j._id}');" style="cursor: pointer;">
          <div class="company-icon-square">
            <i class="${iconClass}"></i>
          </div>
          <div class="match-info">
            <h4>${j.title}</h4>
            <span>${j.company}</span>
          </div>
          <div class="match-percentage-badge">${j.aiRating || 0}% Match</div>
          <div class="match-time">${timeText}</div>
        </div>
      `;
    }).join('');
  } catch (error) {
    console.error(error);
  }
}

function loadSkillProgress(profile) {
  const container = document.getElementById('skillProgressList');
  if (!container) return;

  if (!profile || (!profile.skills && (!profile.learningProgress || profile.learningProgress.length === 0))) {
    container.innerHTML = `<p class="placeholder-text" style="padding: 10px;">Please upload a resume or add skills to view progress.</p>`;
    return;
  }

  let items = [];
  if (profile.learningProgress && profile.learningProgress.length > 0) {
    items = profile.learningProgress.map(p => {
      let percent = 0;
      let color = 'linear-gradient(to right, #3b82f6, #0ea5e9)';
      if (p.status === 'Completed') {
        percent = 100;
        color = 'linear-gradient(to right, #10b981, #34d399)';
      } else if (p.status === 'In Progress') {
        percent = 60;
        color = 'linear-gradient(to right, #6366f1, #a855f7)';
      } else {
        percent = 20;
        color = 'linear-gradient(to right, #f59e0b, #fbbf24)';
      }
      return { skill: p.skill, percent, color };
    });
  } else if (profile.skills && profile.skills.length > 0) {
    const colors = [
      'linear-gradient(to right, #6366f1, #a855f7)',
      'linear-gradient(to right, #3b82f6, #0ea5e9)',
      'linear-gradient(to right, #10b981, #34d399)',
      'linear-gradient(to right, #f59e0b, #fbbf24)'
    ];
    items = profile.skills.slice(0, 4).map((s, idx) => {
      const percent = 90 - (idx * 10);
      const color = colors[idx % colors.length];
      return { skill: s, percent, color };
    });
  }

  container.innerHTML = items.map(item => `
    <div class="skill-progress-item">
      <div class="label-row">
        <span>${item.skill}</span>
        <strong>${item.percent}%</strong>
      </div>
      <div class="progress-track">
        <div class="progress-fill" style="width: ${item.percent}%; background: ${item.color};"></div>
      </div>
    </div>
  `).join('');
}



