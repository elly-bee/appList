
from flask import Flask, jsonify, request, send_from_directory
from flask_swagger_ui import get_swaggerui_blueprint
from functools import wraps
from datetime import datetime, date
from typing import List, Dict, Any, Optional
import json
import os

app = Flask(__name__)

# Swagger UI
SWAGGER_URL = '/api/v1/docs'
API_URL = '/api/v1/openapi.yaml'

swaggerui_blueprint = get_swaggerui_blueprint(
    SWAGGER_URL,
    API_URL,
    config={'app_name': "TaskFlow API"}
)
app.register_blueprint(swaggerui_blueprint)


# =============================================================================
# CONFIGURATION
# =============================================================================

DATA_FILE = "tasks_data.txt"
PRIORITY_ORDER = {'high': 0, 'medium': 1, 'low': 2}
VALID_PRIORITIES = ['high', 'medium', 'low']
VALID_STATUSES = ['active', 'completed', 'all']
VALID_DUE_STATUSES = ['overdue', 'today', 'upcoming', 'all']
VALID_SORT_FIELDS = ['due_date', 'priority', 'title', 'created_at']



def read_tasks_from_file() -> Dict[str, Any]:
    """
    Read all tasks from the text file.
    
    Returns:
        Dictionary with 'tasks' (dict of tasks) and 'next_id' (int)
    """
    if not os.path.exists(DATA_FILE):
        return {"tasks": {}, "next_id": 1}
    
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            content = f.read().strip()
            if not content:
                return {"tasks": {}, "next_id": 1}
            data = json.loads(content)
            # Convert string keys back to integers
            tasks = {int(k): v for k, v in data.get("tasks", {}).items()}
            return {
                "tasks": tasks,
                "next_id": data.get("next_id", 1)
            }
    except (json.JSONDecodeError, IOError) as e:
        print(f"Error reading data file: {e}")
        return {"tasks": {}, "next_id": 1}


def write_tasks_to_file(tasks: Dict[int, Dict], next_id: int) -> bool:
    """
    Write all tasks to the text file.
    
    Args:
        tasks: Dictionary of tasks keyed by ID
        next_id: Next available task ID
    
    Returns:
        True if successful, False otherwise
    """
    try:
        data = {
            "tasks": {str(k): v for k, v in tasks.items()},
            "next_id": next_id,
            "last_updated": datetime.utcnow().isoformat() + "Z"
        }
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except IOError as e:
        print(f"Error writing data file: {e}")
        return False


def get_all_tasks() -> Dict[int, Dict]:
    """Get all tasks from file storage."""
    data = read_tasks_from_file()
    return data["tasks"]


def get_task_by_id(task_id: int) -> Optional[Dict]:
    """Get a single task by ID."""
    tasks = get_all_tasks()
    return tasks.get(task_id)


def save_task(task: Dict) -> bool:
    """Save or update a single task."""
    data = read_tasks_from_file()
    data["tasks"][task["id"]] = task
    return write_tasks_to_file(data["tasks"], data["next_id"])


def delete_task_by_id(task_id: int) -> bool:
    """Delete a task by ID."""
    data = read_tasks_from_file()
    if task_id in data["tasks"]:
        del data["tasks"][task_id]
        return write_tasks_to_file(data["tasks"], data["next_id"])
    return False


def get_next_id() -> int:
    """Get the next available task ID and increment it."""
    data = read_tasks_from_file()
    next_id = data["next_id"]
    data["next_id"] = next_id + 1
    write_tasks_to_file(data["tasks"], data["next_id"])
    return next_id


def init_sample_data():
    """Initialize with sample tasks if data file is empty."""
    data = read_tasks_from_file()
    
    if data["tasks"]:
        print(f"Loaded {len(data['tasks'])} tasks from {DATA_FILE}")
        return
    
    print(f"Initializing sample data in {DATA_FILE}...")
    
    sample_tasks = [
        {"title": "Complete API documentation", "priority": "high", "due_date": "2026-04-12", "category": "Work"},
        {"title": "Review pull requests", "priority": "medium", "due_date": "2026-04-10", "category": "Work", "completed": True},
        {"title": "Buy groceries", "priority": "low", "due_date": "2026-04-11", "category": "Personal"},
        {"title": "Team standup meeting", "priority": "high", "due_date": "2026-04-09", "category": "Work"},
        {"title": "Gym workout", "priority": "medium", "due_date": "2026-04-10", "category": "Health"},
    ]
    
    tasks = {}
    next_id = 1
    
    for task_data in sample_tasks:
        task = create_task_record(
            task_id=next_id,
            title=task_data["title"],
            priority=task_data.get("priority", "medium"),
            due_date=task_data.get("due_date"),
            category=task_data.get("category", "General"),
            completed=task_data.get("completed", False)
        )
        tasks[next_id] = task
        next_id += 1
    
    write_tasks_to_file(tasks, next_id)
    print(f"Created {len(tasks)} sample tasks")


# DUE DATES
def calculate_due_status(due_date_str: str) -> Dict[str, Any]:
    """
    Calculate the status of a due date relative to today.
    
    Args:
        due_date_str: ISO format date string (YYYY-MM-DD)
    
    Returns:
        Dictionary with:
        - label: Human-readable status (Overdue, Today, Tomorrow, X days, or date)
        - days_remaining: Integer days until due (negative if overdue)
        - is_overdue: Boolean
        - is_urgent: Boolean (true if overdue or due today)
    """
    today = date.today()
    due_date = date.fromisoformat(due_date_str)
    days_remaining = (due_date - today).days
    
    is_overdue = days_remaining < 0
    is_urgent = days_remaining <= 0
    
    if days_remaining < 0:
        label = "Overdue"
    elif days_remaining == 0:
        label = "Today"
    elif days_remaining == 1:
        label = "Tomorrow"
    elif days_remaining <= 7:
        label = f"{days_remaining} days"
    else:
        label = due_date.strftime("%b %d")
    
    return {
        "label": label,
        "days_remaining": days_remaining,
        "is_overdue": is_overdue,
        "is_urgent": is_urgent
    }


def filter_by_due_status(tasks: List[Dict], due_status: str) -> List[Dict]:
    """
    Filter tasks by their due date status.
    
    Args:
        tasks: List of task dictionaries
        due_status: One of 'overdue', 'today', 'upcoming', 'all'
    
    Returns:
        Filtered list of tasks
    """
    if due_status == 'all':
        return tasks
    
    filtered = []
    for task in tasks:
        status = task.get('due_status', {})
        days = status.get('days_remaining', 0)
        
        if due_status == 'overdue' and days < 0:
            filtered.append(task)
        elif due_status == 'today' and days == 0:
            filtered.append(task)
        elif due_status == 'upcoming' and days > 0:
            filtered.append(task)
    
    return filtered


def filter_by_date_range(tasks: List[Dict], due_before: Optional[str], due_after: Optional[str]) -> List[Dict]:
    """
    Filter tasks by due date range.
    
    Args:
        tasks: List of task dictionaries
        due_before: ISO date string - include tasks due before this date
        due_after: ISO date string - include tasks due after this date
    
    Returns:
        Filtered list of tasks
    """
    filtered = []
    
    before_date = date.fromisoformat(due_before) if due_before else None
    after_date = date.fromisoformat(due_after) if due_after else None
    
    for task in tasks:
        task_date = date.fromisoformat(task['due_date'])
        
        if before_date and task_date >= before_date:
            continue
        if after_date and task_date <= after_date:
            continue
        
        filtered.append(task)
    
    return filtered



# SEARCH

def search_tasks(tasks: List[Dict], query: str) -> List[Dict]:
    """
    Full-text search across task titles and categories.
    
    Args:
        tasks: List of task dictionaries
        query: Search query string
    
    Returns:
        List of matching tasks sorted by relevance
    """
    if not query or not query.strip():
        return tasks
    
    query_lower = query.lower().strip()
    query_words = query_lower.split()
    results = []
    
    for task in tasks:
        title_lower = task['title'].lower()
        category_lower = task['category'].lower()
        score = 0
        if query_lower in title_lower:
            score += 100
        if query_lower in category_lower:
            score += 50
        for word in query_words:
            if word in title_lower:
                score += 10
            if word in category_lower:
                score += 5
        
        if score > 0:
            results.append((score, task))
    results.sort(key=lambda x: x[0], reverse=True)
    
    return [task for _, task in results]


# PRIORITY LEVELS
def filter_by_priority(tasks: List[Dict], priority: str) -> List[Dict]:
    """
    Filter tasks by priority level.
    
    Args:
        tasks: List of task dictionaries
        priority: Priority level ('high', 'medium', 'low')
    
    Returns:
        Filtered list of tasks
    """
    if priority not in VALID_PRIORITIES:
        return tasks
    
    return [task for task in tasks if task['priority'] == priority]


def sort_by_priority(tasks: List[Dict], ascending: bool = True) -> List[Dict]:
    """
    Sort tasks by priority level.
    
    Args:
        tasks: List of task dictionaries
        ascending: If True, high priority first; if False, low priority first
    
    Returns:
        Sorted list of tasks
    """
    return sorted(
        tasks,
        key=lambda t: PRIORITY_ORDER.get(t['priority'], 99),
        reverse=not ascending
    )


def get_priority_stats(tasks: List[Dict]) -> Dict[str, int]:
    """
    Get count of tasks by priority level.
    
    Args:
        tasks: List of task dictionaries
    
    Returns:
        Dictionary with counts for each priority level
    """
    stats = {'high': 0, 'medium': 0, 'low': 0}
    for task in tasks:
        priority = task.get('priority', 'medium')
        if priority in stats:
            stats[priority] += 1
    return stats


#HELPER FUNCTIONS
def create_task_record(task_id: int, title: str, priority: str = 'medium', 
                       due_date: Optional[str] = None, category: str = 'General',
                       completed: bool = False) -> Dict[str, Any]:
    """Create a new task record with all fields."""
    now = datetime.utcnow().isoformat() + "Z"
    task_due_date = due_date or date.today().isoformat()
    
    return {
        "id": task_id,
        "title": title,
        "completed": completed,
        "priority": priority,
        "due_date": task_due_date,
        "category": category,
        "created_at": now,
        "updated_at": now
    }

def enrich_task(task: Dict) -> Dict:
    """Add computed fields (due_status) to a task."""
    enriched = task.copy()
    enriched['due_status'] = calculate_due_status(task['due_date'])
    return enriched

def filter_by_status(tasks: List[Dict], status: str) -> List[Dict]:
    """Filter tasks by completion status."""
    if status == 'all':
        return tasks
    elif status == 'completed':
        return [t for t in tasks if t['completed']]
    elif status == 'active':
        return [t for t in tasks if not t['completed']]
    return tasks

def sort_tasks(tasks: List[Dict], sort_by: str, ascending: bool = True) -> List[Dict]:
    """Sort tasks by specified field."""
    if sort_by == 'priority':
        return sort_by_priority(tasks, ascending)
    elif sort_by == 'due_date':
        return sorted(tasks, key=lambda t: t['due_date'], reverse=not ascending)
    elif sort_by == 'title':
        return sorted(tasks, key=lambda t: t['title'].lower(), reverse=not ascending)
    elif sort_by == 'created_at':
        return sorted(tasks, key=lambda t: t['created_at'], reverse=not ascending)
    return tasks


# VALIDATION
def validate_task_input(data: Dict, is_update: bool = False) -> List[Dict]:
    """Validate task input data."""
    errors = []
    
    if not is_update:
        if 'title' not in data or not data.get('title'):
            errors.append({"field": "title", "message": "Title is required"})
    
    if 'title' in data:
        title = data['title']
        if not isinstance(title, str):
            errors.append({"field": "title", "message": "Title must be a string"})
        elif len(title.strip()) < 1:
            errors.append({"field": "title", "message": "Title cannot be empty"})
        elif len(title) > 200:
            errors.append({"field": "title", "message": "Title must not exceed 200 characters"})
    
    if 'priority' in data:
        if data['priority'] not in VALID_PRIORITIES:
            errors.append({
                "field": "priority",
                "message": f"Priority must be one of: {', '.join(VALID_PRIORITIES)}"
            })
    
    if 'due_date' in data and data['due_date']:
        try:
            date.fromisoformat(data['due_date'])
        except ValueError:
            errors.append({
                "field": "due_date",
                "message": "Due date must be in ISO format (YYYY-MM-DD)"
            })
    
    if 'category' in data:
        category = data['category']
        if not isinstance(category, str):
            errors.append({"field": "category", "message": "Category must be a string"})
        elif len(category) > 50:
            errors.append({"field": "category", "message": "Category must not exceed 50 characters"})
    
    if 'completed' in data:
        if not isinstance(data['completed'], bool):
            errors.append({"field": "completed", "message": "Completed must be a boolean"})
    
    return errors


def validate_date(date_str: str) -> bool:
    """Validate ISO date format."""
    try:
        date.fromisoformat(date_str)
        return True
    except ValueError:
        return False


# EXCEPTIONS

class APIError(Exception):
    def __init__(self, message, code, status_code=400, details=None):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or []
        super().__init__(self.message)


class ValidationError(APIError):
    def __init__(self, message, details=None):
        super().__init__(message, "VALIDATION_ERROR", 400, details)


class NotFoundError(APIError):
    def __init__(self, message):
        super().__init__(message, "NOT_FOUND", 404)

# ERROR HANDLERS
@app.errorhandler(APIError)
def handle_api_error(error):
    response = {
        "success": False,
        "error": {
            "code": error.code,
            "message": error.message
        }
    }
    if error.details:
        response["error"]["details"] = error.details
    return jsonify(response), error.status_code


@app.errorhandler(400)
def handle_bad_request(error):
    return jsonify({
        "success": False,
        "error": {"code": "BAD_REQUEST", "message": "Invalid JSON in request body"}
    }), 400


@app.errorhandler(404)
def handle_not_found(error):
    return jsonify({
        "success": False,
        "error": {"code": "NOT_FOUND", "message": "Endpoint not found"}
    }), 404


@app.errorhandler(500)
def handle_internal_error(error):
    return jsonify({
        "success": False,
        "error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred"}
    }), 500



# MIDDLEWARE

def require_json(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if request.method in ['POST', 'PUT', 'PATCH']:
            if not request.is_json:
                raise ValidationError("Content-Type must be application/json")
        return f(*args, **kwargs)
    return decorated


# API ROUTES

@app.route('/api/v1/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    task_count = len(get_all_tasks())
    return jsonify({
        "success": True,
        "message": "TaskFlow API is running",
        "version": "1.0.0",
        "storage": DATA_FILE,
        "task_count": task_count,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    })


@app.route('/api/v1/tasks', methods=['GET'])
def list_tasks():
    """GET /api/v1/tasks - List all tasks with filtering and sorting."""
    priority = request.args.get('priority')
    status = request.args.get('status', 'all')
    due_status = request.args.get('due_status', 'all')
    due_before = request.args.get('due_before')
    due_after = request.args.get('due_after')
    sort_by_param = request.args.get('sort_by', 'due_date')
    sort_order = request.args.get('sort_order', 'asc')
    
    if priority and priority not in VALID_PRIORITIES:
        raise ValidationError(f"Invalid priority. Must be one of: {', '.join(VALID_PRIORITIES)}")
    if status not in VALID_STATUSES:
        raise ValidationError(f"Invalid status. Must be one of: {', '.join(VALID_STATUSES)}")
    if due_status not in VALID_DUE_STATUSES:
        raise ValidationError(f"Invalid due_status. Must be one of: {', '.join(VALID_DUE_STATUSES)}")
    if sort_by_param not in VALID_SORT_FIELDS:
        raise ValidationError(f"Invalid sort_by. Must be one of: {', '.join(VALID_SORT_FIELDS)}")
    if due_before and not validate_date(due_before):
        raise ValidationError("Invalid due_before date format. Use ISO format (YYYY-MM-DD)")
    if due_after and not validate_date(due_after):
        raise ValidationError("Invalid due_after date format. Use ISO format (YYYY-MM-DD)")
    tasks = [enrich_task(t) for t in get_all_tasks().values()]
    
    filters_applied = {}
    
    if priority:
        tasks = filter_by_priority(tasks, priority)
        filters_applied['priority'] = priority
    
    if status != 'all':
        tasks = filter_by_status(tasks, status)
        filters_applied['status'] = status
    
    if due_status != 'all':
        tasks = filter_by_due_status(tasks, due_status)
        filters_applied['due_status'] = due_status
    
    if due_before or due_after:
        tasks = filter_by_date_range(tasks, due_before, due_after)
        if due_before:
            filters_applied['due_before'] = due_before
        if due_after:
            filters_applied['due_after'] = due_after
    
    ascending = sort_order == 'asc'
    tasks = sort_tasks(tasks, sort_by_param, ascending)
    filters_applied['sort_by'] = sort_by_param
    filters_applied['sort_order'] = sort_order
    
    return jsonify({
        "success": True,
        "data": tasks,
        "count": len(tasks),
        "filters_applied": filters_applied
    })


@app.route('/api/v1/tasks', methods=['POST'])
@require_json
def create_task():
    """POST /api/v1/tasks - Create a new task."""
    data = request.get_json()
    
    errors = validate_task_input(data)
    if errors:
        raise ValidationError("Invalid input data", errors)
    
    task_id = get_next_id()
    
    task = create_task_record(
        task_id=task_id,
        title=data['title'].strip(),
        priority=data.get('priority', 'medium'),
        due_date=data.get('due_date'),
        category=data.get('category', 'General').strip() if data.get('category') else 'General'
    )
    
    save_task(task)
    
    return jsonify({
        "success": True,
        "message": "Task created successfully",
        "data": enrich_task(task)
    }), 201


@app.route('/api/v1/tasks/search', methods=['GET'])
def search_tasks_endpoint():
    """GET /api/v1/tasks/search - Search tasks by query string."""
    query = request.args.get('q', '').strip()
    priority = request.args.get('priority')
    status = request.args.get('status', 'all')
    
    if not query:
        raise ValidationError("Search query 'q' is required")
    
    if len(query) > 100:
        raise ValidationError("Search query must not exceed 100 characters")
    
    tasks = [enrich_task(t) for t in get_all_tasks().values()]
    tasks = search_tasks(tasks, query)
    
    if priority and priority in VALID_PRIORITIES:
        tasks = filter_by_priority(tasks, priority)
    
    if status in ['active', 'completed']:
        tasks = filter_by_status(tasks, status)
    
    return jsonify({
        "success": True,
        "query": query,
        "data": tasks,
        "count": len(tasks)
    })


@app.route('/api/v1/tasks/<int:task_id>', methods=['GET'])
def get_task(task_id):
    """GET /api/v1/tasks/{taskId} - Get a specific task."""
    task = get_task_by_id(task_id)
    if not task:
        raise NotFoundError(f"Task with ID {task_id} not found")
    
    return jsonify({
        "success": True,
        "data": enrich_task(task)
    })


@app.route('/api/v1/tasks/<int:task_id>', methods=['PUT'])
@require_json
def update_task(task_id):
    """PUT /api/v1/tasks/{taskId} - Update a task."""
    task = get_task_by_id(task_id)
    if not task:
        raise NotFoundError(f"Task with ID {task_id} not found")
    
    data = request.get_json()
    
    errors = validate_task_input(data, is_update=True)
    if errors:
        raise ValidationError("Invalid input data", errors)
    
    if 'title' in data:
        task['title'] = data['title'].strip()
    if 'priority' in data:
        task['priority'] = data['priority']
    if 'due_date' in data:
        task['due_date'] = data['due_date']
    if 'category' in data:
        task['category'] = data['category'].strip() if data['category'] else 'General'
    if 'completed' in data:
        task['completed'] = data['completed']
    
    task['updated_at'] = datetime.utcnow().isoformat() + "Z"
    
    save_task(task)
    
    return jsonify({
        "success": True,
        "message": "Task updated successfully",
        "data": enrich_task(task)
    })


@app.route('/api/v1/tasks/<int:task_id>', methods=['DELETE'])
def delete_task(task_id):
    """DELETE /api/v1/tasks/{taskId} - Delete a task."""
    task = get_task_by_id(task_id)
    if not task:
        raise NotFoundError(f"Task with ID {task_id} not found")
    
    delete_task_by_id(task_id)
    
    return jsonify({
        "success": True,
        "message": "Task deleted successfully"
    })


@app.route('/api/v1/tasks/<int:task_id>/complete', methods=['POST'])
def toggle_complete(task_id):
    """POST /api/v1/tasks/{taskId}/complete - Toggle task completion."""
    task = get_task_by_id(task_id)
    if not task:
        raise NotFoundError(f"Task with ID {task_id} not found")
    
    task['completed'] = not task['completed']
    task['updated_at'] = datetime.utcnow().isoformat() + "Z"
    
    save_task(task)
    
    return jsonify({
        "success": True,
        "message": f"Task marked as {'completed' if task['completed'] else 'active'}",
        "data": enrich_task(task)
    })


@app.route('/api/v1/tasks/stats', methods=['GET'])
def get_stats():
    """GET /api/v1/tasks/stats - Get task statistics."""
    tasks = list(get_all_tasks().values())
    enriched = [enrich_task(t) for t in tasks]
    
    total = len(tasks)
    completed = sum(1 for t in tasks if t['completed'])
    active = total - completed
    overdue = sum(1 for t in enriched if not t['completed'] and t['due_status']['is_overdue'])
    due_today = sum(1 for t in enriched if not t['completed'] and t['due_status']['days_remaining'] == 0)
    
    by_priority = get_priority_stats(tasks)
    
    by_category = {}
    for task in tasks:
        cat = task['category']
        by_category[cat] = by_category.get(cat, 0) + 1
    
    return jsonify({
        "success": True,
        "data": {
            "total": total,
            "completed": completed,
            "active": active,
            "overdue": overdue,
            "due_today": due_today,
            "by_priority": by_priority,
            "by_category": by_category
        }
    })


@app.route('/api/v1/openapi.yaml', methods=['GET'])
def serve_openapi_spec():
    """Serve the OpenAPI YAML spec file."""
    return send_from_directory(os.path.dirname(os.path.abspath(__file__)), 'openapi.yaml')


# MAIN

if __name__ == '__main__':
    init_sample_data()
    print("=" * 60)
    print("TaskFlow API v1.0.0 (File-Based Storage)")
    print("=" * 60)
    print(f"Data File: {os.path.abspath(DATA_FILE)}")
    print("Features: Due Dates | Search | Priority Levels")
    print("-" * 60)
    print("Server: http://localhost:5000")
    print("API Base: http://localhost:5000/api/v1")
    print("Docs: http://localhost:5000/api/v1/docs")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5000)
