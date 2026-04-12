let tasks = [];
let apiConnected = false;
const today = new Date().toISOString().split('T')[0];
const categoryIcons = { work: '', personal: '', shopping: '', health: '' };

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
        const baseUrl = getApiUrl().replace('/api', '');
        const response = await fetch(`${baseUrl}/`);
        if (response.ok) {
            statusEl.className = 'api-status connected';
            textEl.textContent = 'Connected';
            apiConnected = true;
            loadTasks();
            showToast('Connected to API', 'success');
        } else throw new Error('Health check failed');
    } catch (error) {
        statusEl.className = 'api-status disconnected';
        textEl.textContent = 'Disconnected';
        apiConnected = false;
        showToast('Failed to connect to API', 'error');
    }
}

async function loadTasks() {
    if (!apiConnected) {
        document.getElementById('task-list').innerHTML = '<div class="empty-state">Connect to API to load tasks</div>';
        return;
    }
    const container = document.getElementById('task-list');
    container.innerHTML = '<div class="loading">Loading tasks</div>';
    try {
        const data = await apiRequest('/tasks');
        tasks = data.data || [];
        updateStats();
        filterTasks();
    } catch (error) {
        container.innerHTML = `<div class="empty-state">Error: ${error.message}</div>`;
        showToast(error.message, 'error');
    }
}

async function addTask() {
    const title = document.getElementById('new-title').value.trim();
    const description = document.getElementById('new-desc').value.trim();
    const due_date = document.getElementById('new-due').value || null;
    const priority = document.getElementById('new-priority').value;
    const category = document.getElementById('new-category').value;
    const errorEl = document.getElementById('add-error');
    const btn = document.getElementById('btn-add-task');
    errorEl.style.display = 'none';
    if (!title) { errorEl.textContent = 'Please enter a task title'; errorEl.style.display = 'block'; return; }
    btn.disabled = true; btn.textContent = 'Creating...';
    try {
        await apiRequest('/tasks', {
            method: 'POST',
            body: JSON.stringify({ title, description, due_date, priority, category })
        });
        hideAddTask();
        loadTasks();
        showToast('Task created successfully', 'success');
    } catch (error) {
        errorEl.textContent = error.message;
        errorEl.style.display = 'block';
    } finally { btn.disabled = false; btn.textContent = 'Create task'; }
}

async function toggleTask(id) {
    try {
        await apiRequest(`/tasks/${id}/toggle`, { method: 'POST' });
        loadTasks();
    } catch (error) { showToast(error.message, 'error'); }
}

async function deleteTask(id) {
    if (!confirm('Are you sure you want to delete this task?')) return;
    try {
        await apiRequest(`/tasks/${id}`, { method: 'DELETE' });
        loadTasks();
        showToast('Task deleted successfully', 'success');
    } catch (error) { showToast(error.message, 'error'); }
}

function isOverdue(task) {
    if (task.completed || !task.due_date) return false;
    return task.due_date < today;
}

function formatDate(dateStr) {
    if (!dateStr) return 'No due date';
    const d = new Date(dateStr + 'T00:00:00');
    return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
}

function updateStats() {
    const total = tasks.length;
    const done = tasks.filter(t => t.completed).length;
    const overdue = tasks.filter(t => isOverdue(t)).length;
    document.getElementById('stat-total').textContent = total;
    document.getElementById('stat-done').textContent = done;
    document.getElementById('stat-pending').textContent = total - done;
    document.getElementById('stat-overdue').textContent = overdue;
}

function renderTasks(list) {
    const container = document.getElementById('task-list');
    if (!list.length) { container.innerHTML = '<div class="empty-state">No tasks found</div>'; return; }
    list.sort((a, b) => {
        if (a.completed !== b.completed) return a.completed ? 1 : -1;
        const priorityOrder = { high: 0, medium: 1, low: 2 };
        if ((priorityOrder[a.priority] || 1) !== (priorityOrder[b.priority] || 1)) return (priorityOrder[a.priority] || 1) - (priorityOrder[b.priority] || 1);
        return (a.due_date || '9999') < (b.due_date || '9999') ? -1 : 1;
    });
    container.innerHTML = list.map(t => {
        const overdue = isOverdue(t);
        const priority = t.priority || 'medium';
        const category = t.category || 'work';
        return `<div class="task-card ${t.completed ? 'completed' : ''} ${overdue ? 'overdue' : ''}"><div class="task-header"><input type="checkbox" class="task-checkbox" ${t.completed ? 'checked' : ''} onchange="toggleTask('${t.id}')"><div class="task-content"><div class="task-title-row"><span class="task-title ${t.completed ? 'completed' : ''}">${t.title}</span><span class="priority-badge priority-${priority}">${priority}</span><span class="category-badge">${categoryIcons[category] || ''} ${category}</span></div>${t.description ? `<p class="task-description">${t.description}</p>` : ''}<div class="task-meta ${overdue ? 'overdue' : ''}">${overdue ? 'Overdue: ' : ''}${formatDate(t.due_date)}</div></div><button class="btn-danger" onclick="deleteTask('${t.id}')">Delete</button></div></div>`;
    }).join('');
}

function filterTasks() {
    const search = document.getElementById('search').value.toLowerCase();
    const priority = document.getElementById('filter-priority').value;
    const category = document.getElementById('filter-category').value;
    const status = document.getElementById('filter-status').value;
    let filtered = tasks.filter(t => {
        const matchesSearch = t.title.toLowerCase().includes(search) || (t.description || '').toLowerCase().includes(search);
        const matchesPriority = !priority || t.priority === priority;
        const matchesCategory = !category || t.category === category;
        let matchesStatus = true;
        if (status === 'pending') matchesStatus = !t.completed;
        else if (status === 'completed') matchesStatus = t.completed;
        else if (status === 'overdue') matchesStatus = isOverdue(t);
        return matchesSearch && matchesPriority && matchesCategory && matchesStatus;
    });
    renderTasks(filtered);
}

function showAddTask() {
    document.getElementById('modal-overlay').style.display = 'block';
    document.getElementById('add-task-modal').style.display = 'block';
    document.getElementById('add-error').style.display = 'none';
    const tomorrow = new Date(Date.now() + 86400000).toISOString().split('T')[0];
    document.getElementById('new-due').value = tomorrow;
}

function hideAddTask() {
    document.getElementById('modal-overlay').style.display = 'none';
    document.getElementById('add-task-modal').style.display = 'none';
    document.getElementById('new-title').value = '';
    document.getElementById('new-desc').value = '';
    document.getElementById('new-due').value = '';
    document.getElementById('new-priority').value = 'medium';
    document.getElementById('new-category').value = 'work';
}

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
