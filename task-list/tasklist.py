from flask import Flask, request, jsonify, render_template_string
from datetime import datetime
import uuid

app = Flask(__name__)

@app.after_request
def after_request(response):
    """Add CORS headers to all responses"""
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response

@app.route('/api/tasks', methods=['OPTIONS'])
@app.route('/api/tasks/<task_id>', methods=['OPTIONS'])
@app.route('/api/tasks/<task_id>/toggle', methods=['OPTIONS'])
def handle_options(task_id=None):
    """Handle preflight OPTIONS requests"""
    return '', 204

# IN-MEMORY DATABASE

tasks_db = {
    "task-004": {
        "id": "task-004",
        "title": "Buy groceries",
        "description": "Milk, eggs, bread, vegetables",
        "completed": False,
        "due_date": "2025-04-12",
        "priority": "low",
        "category": "shopping",
        "created_at": "2025-04-04T08:00:00Z"
    },
    "task-005": {
        "id": "task-005",
        "title": "Schedule appointment",
        "description": "",
        "completed": False,
        "due_date": "2025-04-10",
        "priority": "medium",
        "category": "health",
        "created_at": "2025-04-05T11:00:00Z"
    }
}


# HTML TEMPLATE (Simple UI)

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Task List</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { 
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            max-width: 800px; 
            margin: 0 auto; 
            padding: 20px;
            background: #f5f5f5;
        }
        h1 { color: #333; margin-bottom: 20px; }
        .task-form { 
            background: white; 
            padding: 20px; 
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            margin-bottom: 20px;
        }
        .task-form input, .task-form textarea {
            width: 100%;
            padding: 10px;
            margin-bottom: 10px;
            border: 1px solid #ddd;
            border-radius: 4px;
        }
        .task-form button {
            background: #4CAF50;
            color: white;
            padding: 10px 20px;
            border: none;
            border-radius: 4px;
            cursor: pointer;
        }
        .task-form button:hover { background: #45a049; }
        .task-list { list-style: none; }
        .task-item {
            background: white;
            padding: 15px;
            margin-bottom: 10px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            display: flex;
            align-items: flex-start;
            gap: 15px;
        }
        .task-item.completed { opacity: 0.6; }
        .task-item.completed .task-title { text-decoration: line-through; }
        .task-checkbox { width: 24px; height: 24px; cursor: pointer; }
        .task-content { flex: 1; }
        .task-title { font-weight: bold; margin-bottom: 5px; }
        .task-description { color: #666; font-size: 0.9em; }
        .task-meta { font-size: 0.8em; color: #999; margin-top: 5px; }
        .task-actions { display: flex; gap: 10px; }
        .btn-delete {
            background: #ff4444;
            color: white;
            padding: 5px 10px;
            border: none;
            border-radius: 4px;
            cursor: pointer;
        }
        .stats { 
            background: #e3f2fd;
            padding: 15px;
            border-radius: 8px;
            margin-bottom: 20px;
        }
    </style>
</head>
<body>
    <h1>Task List</h1>
    
    <div class="stats">
        <strong>Total:</strong> {{ total }} tasks | 
        <strong>Completed:</strong> {{ completed }} | 
        <strong>Pending:</strong> {{ pending }}
    </div>
    
    <div class="task-form">
        <h3>Add New Task</h3>
        <form id="addTaskForm">
            <input type="text" id="title" placeholder="Task title" required>
            <textarea id="description" placeholder="Description (optional)" rows="2"></textarea>
            <!-- FEATURE PLACEHOLDERS: Add fields here for due_date, priority, category -->
            <button type="submit">Add Task</button>
        </form>
    </div>
    
    <!-- FEATURE PLACEHOLDER: Add search bar here -->
    
    <ul class="task-list" id="taskList">
        {% for task in tasks %}
        <li class="task-item {{ 'completed' if task.completed else '' }}" data-id="{{ task.id }}">
            <input type="checkbox" class="task-checkbox" 
                   {{ 'checked' if task.completed else '' }}
                   onchange="toggleTask('{{ task.id }}')">
            <div class="task-content">
                <div class="task-title">{{ task.title }}</div>
                {% if task.description %}
                <div class="task-description">{{ task.description }}</div>
                {% endif %}
                <div class="task-meta">
                    Created: {{ task.created_at[:10] }}
                    <!-- FEATURE PLACEHOLDERS: Display due_date, priority, category here -->
                </div>
            </div>
            <div class="task-actions">
                <button class="btn-delete" onclick="deleteTask('{{ task.id }}')">Delete</button>
            </div>
        </li>
        {% endfor %}
    </ul>
    
    <script>
        // Add new task
        document.getElementById('addTaskForm').addEventListener('submit', async (e) => {
            e.preventDefault();
            const title = document.getElementById('title').value;
            const description = document.getElementById('description').value;
            
            // FEATURE PLACEHOLDER: Collect due_date, priority, category values
            
            const response = await fetch('/api/tasks', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ title, description })
            });
            
            if (response.ok) {
                window.location.reload();
            }
        });
        
        // Toggle task completion
        async function toggleTask(id) {
            await fetch(`/api/tasks/${id}/toggle`, { method: 'POST' });
            window.location.reload();
        }
        
        // Delete task
        async function deleteTask(id) {
            if (confirm('Delete this task?')) {
                await fetch(`/api/tasks/${id}`, { method: 'DELETE' });
                window.location.reload();
            }
        }
        
        // FEATURE PLACEHOLDER: Add search function
    </script>
</body>
</html>
"""


# ROUTES

@app.route('/')
def index():
    """Render the task list UI"""
    tasks = sorted(tasks_db.values(), key=lambda t: t['created_at'], reverse=True)
    total = len(tasks)
    completed = sum(1 for t in tasks if t['completed'])
    pending = total - completed
    
    return render_template_string(
        HTML_TEMPLATE,
        tasks=tasks,
        total=total,
        completed=completed,
        pending=pending
    )


@app.route('/api/tasks', methods=['GET'])
def list_tasks():
    """List all tasks"""
    # FEATURE PLACEHOLDER: Add filtering by search, priority, category, due_date
    tasks = list(tasks_db.values())
    return jsonify({
        "success": True,
        "data": tasks,
        "count": len(tasks)
    })


@app.route('/api/tasks', methods=['POST'])
def create_task():
    """Create a new task"""
    data = request.get_json()
    
    if not data or not data.get('title'):
        return jsonify({"success": False, "error": "Title is required"}), 400
    
    task_id = f"task-{uuid.uuid4().hex[:8]}"
    task = {
        "id": task_id,
        "title": data['title'].strip(),
        "description": data.get('description', '').strip(),
        "completed": False,
        "due_date": data.get('due_date'),
        "priority": data.get('priority', 'medium'),
        "category": data.get('category', 'work'),
        "created_at": datetime.utcnow().isoformat() + "Z"
    }
    
    tasks_db[task_id] = task
    return jsonify({"success": True, "data": task}), 201


@app.route('/api/tasks/<task_id>', methods=['GET'])
def get_task(task_id):
    """Get a specific task"""
    if task_id not in tasks_db:
        return jsonify({"success": False, "error": "Task not found"}), 404
    return jsonify({"success": True, "data": tasks_db[task_id]})


@app.route('/api/tasks/<task_id>', methods=['PUT'])
def update_task(task_id):
    """Update a task"""
    if task_id not in tasks_db:
        return jsonify({"success": False, "error": "Task not found"}), 404
    
    data = request.get_json()
    task = tasks_db[task_id]
    
    if 'title' in data:
        task['title'] = data['title'].strip()
    if 'description' in data:
        task['description'] = data['description'].strip()
    if 'completed' in data:
        task['completed'] = bool(data['completed'])
    
    return jsonify({"success": True, "data": task})


@app.route('/api/tasks/<task_id>', methods=['DELETE'])
def delete_task(task_id):
    """Delete a task"""
    if task_id not in tasks_db:
        return jsonify({"success": False, "error": "Task not found"}), 404
    
    del tasks_db[task_id]
    return jsonify({"success": True, "message": "Task deleted"})


@app.route('/api/tasks/<task_id>/toggle', methods=['POST'])
def toggle_task(task_id):
    """Toggle task completion status"""
    if task_id not in tasks_db:
        return jsonify({"success": False, "error": "Task not found"}), 404
    
    tasks_db[task_id]['completed'] = not tasks_db[task_id]['completed']
    return jsonify({"success": True, "data": tasks_db[task_id]})



# MAIN TASKLIST APP ENTRY POINT

if __name__ == '__main__':
    print("  Task List Application")
    print("  http://localhost:5001")
    app.run(debug=True, host='0.0.0.0', port=5001)
