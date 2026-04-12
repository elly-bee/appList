let students = [];
let apiConnected = false;

function getApiUrl() { return document.getElementById('api-url').value.replace(/\/$/, ''); }

async function apiRequest(endpoint, options = {}) {
    const url = `${getApiUrl()}${endpoint}`;
    try {
        const response = await fetch(url, {
            ...options,
            headers: { 'Content-Type': 'application/json', ...options.headers }
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
        return data;
    } catch (error) {
        if (error.name === 'TypeError') throw new Error('Cannot connect to API. Is the server running?');
        throw error;
    }
}

async function checkApiConnection() {
    const statusEl = document.getElementById('api-status');
    const textEl = document.getElementById('status-text');
    try {
        const baseUrl = getApiUrl().replace('/api/v1', '');
        const response = await fetch(`${baseUrl}/health`);
        if (response.ok) {
            statusEl.className = 'api-status connected';
            textEl.textContent = 'Connected';
            apiConnected = true;
            loadStudents();
            showToast('Connected to API', 'success');
        } else throw new Error('Health check failed');
    } catch (error) {
        statusEl.className = 'api-status disconnected';
        textEl.textContent = 'Disconnected';
        apiConnected = false;
        showToast('Failed to connect to API', 'error');
    }
}

async function loadStudents() {
    if (!apiConnected) {
        document.getElementById('student-list').innerHTML = '<div class="empty-state">Connect to API to load students</div>';
        return;
    }
    const container = document.getElementById('student-list');
    container.innerHTML = '<div class="loading">Loading students</div>';
    try {
        const subject = document.getElementById('filter-subject').value;
        const minGrade = document.getElementById('filter-min-grade').value;
        let endpoint = '/students';
        const params = new URLSearchParams();
        if (subject) params.append('subject', subject);
        if (minGrade) params.append('min_grade', minGrade);
        if (params.toString()) endpoint += `?${params}`;
        const data = await apiRequest(endpoint);
        students = data.data || [];
        updateStats();
        updateSubjectFilter();
        filterStudents();
    } catch (error) {
        container.innerHTML = `<div class="empty-state">Error: ${error.message}</div>`;
        showToast(error.message, 'error');
    }
}

async function addStudent() {
    const name = document.getElementById('new-name').value.trim();
    const email = document.getElementById('new-email').value.trim();
    const subject = document.getElementById('new-subject').value.trim();
    const grade = document.getElementById('new-grade').value;
    const errorEl = document.getElementById('add-error');
    const btn = document.getElementById('btn-add-student');
    errorEl.style.display = 'none';
    const grades = {};
    if (subject && grade) grades[subject] = parseFloat(grade);
    btn.disabled = true; btn.textContent = 'Creating...';
    try {
        await apiRequest('/students', { method: 'POST', body: JSON.stringify({ name, email, grades }) });
        hideAddStudent();
        loadStudents();
        showToast('Student created successfully', 'success');
    } catch (error) {
        errorEl.textContent = error.message;
        errorEl.style.display = 'block';
    } finally { btn.disabled = false; btn.textContent = 'Create student'; }
}

async function saveGrade() {
    const id = document.getElementById('grade-student-id').value;
    const subject = document.getElementById('grade-subject').value.trim();
    const grade = parseFloat(document.getElementById('grade-value').value);
    const errorEl = document.getElementById('grade-error');
    const btn = document.getElementById('btn-save-grade');
    errorEl.style.display = 'none';
    btn.disabled = true; btn.textContent = 'Saving...';
    try {
        await apiRequest(`/students/${id}/grades`, { method: 'POST', body: JSON.stringify({ subject, grade }) });
        hideGradeModal();
        loadStudents();
        showToast('Grade added successfully', 'success');
    } catch (error) {
        errorEl.textContent = error.message;
        errorEl.style.display = 'block';
    } finally { btn.disabled = false; btn.textContent = 'Save grade'; }
}

async function deleteStudent(id, name) {
    if (!confirm(`Are you sure you want to delete ${name}?`)) return;
    try {
        await apiRequest(`/students/${id}`, { method: 'DELETE' });
        loadStudents();
        showToast('Student deleted successfully', 'success');
    } catch (error) { showToast(error.message, 'error'); }
}

function getGradeColor(avg) {
    if (avg >= 90) return '#0F6E56';
    if (avg >= 80) return '#185FA5';
    if (avg >= 70) return '#BA7517';
    return '#A32D2D';
}

function updateStats() {
    document.getElementById('stat-total').textContent = students.length;
    if (students.length === 0) {
        document.getElementById('stat-avg').textContent = '0';
        document.getElementById('stat-top').textContent = '-';
        document.getElementById('stat-subjects').textContent = '0';
        return;
    }
    const allAvgs = students.map(s => s.average || 0);
    const classAvg = Math.round(allAvgs.reduce((a, b) => a + b, 0) / allAvgs.length * 10) / 10;
    document.getElementById('stat-avg').textContent = classAvg;
    const topStudent = students.reduce((best, s) => (s.average || 0) > (best.average || 0) ? s : best, students[0]);
    document.getElementById('stat-top').textContent = topStudent.name.split(' ')[0];
    const subjects = new Set();
    students.forEach(s => Object.keys(s.grades || {}).forEach(sub => subjects.add(sub)));
    document.getElementById('stat-subjects').textContent = subjects.size;
}

function updateSubjectFilter() {
    const select = document.getElementById('filter-subject');
    const currentValue = select.value;
    const subjects = new Set();
    students.forEach(s => Object.keys(s.grades || {}).forEach(sub => subjects.add(sub)));
    select.innerHTML = '<option value="">All subjects</option>' + [...subjects].sort().map(s => `<option value="${s}">${s}</option>`).join('');
    select.value = currentValue;
}

function renderStudents(list) {
    const container = document.getElementById('student-list');
    if (!list.length) { container.innerHTML = '<div class="empty-state">No students found</div>'; return; }
    container.innerHTML = list.map(s => {
        const avg = s.average || 0;
        const initials = s.name.split(' ').map(n => n[0]).join('').slice(0, 2);
        const gradeList = Object.entries(s.grades || {}).map(([sub, grade]) => `<span class="grade-tag">${sub}: <strong>${grade}</strong></span>`).join('');
        return `<div class="student-card"><div class="student-header"><div class="avatar">${initials}</div><div class="student-info"><div class="student-name">${s.name}<span class="grade-badge" style="background: ${getGradeColor(avg)}22; color: ${getGradeColor(avg)};">Avg: ${avg}</span></div><p class="student-email">${s.email}</p></div><div class="actions"><button onclick="showGradeModal('${s.id}', '${s.name}')">+ Grade</button><button class="btn-danger" onclick="deleteStudent('${s.id}', '${s.name}')">Delete</button></div></div><div class="grades-list">${gradeList || '<span style="color: var(--color-text-tertiary);">No grades yet</span>'}</div></div>`;
    }).join('');
}

function filterStudents() {
    const search = document.getElementById('search').value.toLowerCase();
    let filtered = students.filter(s => s.name.toLowerCase().includes(search) || s.email.toLowerCase().includes(search));
    renderStudents(filtered);
}

function closeModals() { hideAddStudent(); hideGradeModal(); }
function showAddStudent() { document.getElementById('modal-overlay').style.display = 'block'; document.getElementById('add-student-modal').style.display = 'block'; document.getElementById('add-error').style.display = 'none'; }
function hideAddStudent() { document.getElementById('modal-overlay').style.display = 'none'; document.getElementById('add-student-modal').style.display = 'none'; ['new-name','new-email','new-subject','new-grade'].forEach(id => document.getElementById(id).value = ''); }
function showGradeModal(id, name) { document.getElementById('modal-overlay').style.display = 'block'; document.getElementById('grade-modal').style.display = 'block'; document.getElementById('grade-student-id').value = id; document.getElementById('grade-student-name').textContent = name; document.getElementById('grade-error').style.display = 'none'; }
function hideGradeModal() { document.getElementById('modal-overlay').style.display = 'none'; document.getElementById('grade-modal').style.display = 'none'; document.getElementById('grade-subject').value = ''; document.getElementById('grade-value').value = ''; }

function showToast(message, type = 'success') {
    const existing = document.querySelector('.toast');
    if (existing) existing.remove();
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}

document.addEventListener('DOMContentLoaded', () => checkApiConnection());
