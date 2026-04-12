from flask import Flask, request, jsonify
from functools import wraps
from datetime import datetime
from flasgger import Swagger
import uuid
import re

app = Flask(__name__)

swagger_config = {
    "headers": [],
    "specs": [
        {
            "endpoint": "apispec",
            "route": "/apispec.json",
            "rule_filter": lambda rule: True,
            "model_filter": lambda tag: True,
        }
    ],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/apidocs",
}

swagger_template = {
    "info": {
        "title": "Student Grades API",
        "description": "API for managing students and their grades",
        "version": "1.0.0",
    },
    "basePath": "/",
    "schemes": ["http"],
    "consumes": ["application/json"],
    "produces": ["application/json"],
    "definitions": {
        "Student": {
            "type": "object",
            "properties": {
                "id": {"type": "string", "example": "550e8400-e29b-41d4-a716-446655440001"},
                "name": {"type": "string", "example": "Alice Banda"},
                "email": {"type": "string", "example": "alice.banda@university.edu"},
                "grades": {
                    "type": "object",
                    "additionalProperties": {"type": "number"},
                    "example": {"Mathematics": 92, "Physics": 88}
                },
                "average": {"type": "number", "example": 90.0},
                "created_at": {"type": "string", "example": "2025-01-15T10:30:00Z"},
                "updated_at": {"type": "string", "example": "2025-01-15T10:30:00Z"}
            }
        },
        "Error": {
            "type": "object",
            "properties": {
                "success": {"type": "boolean", "example": False},
                "error": {"type": "string", "example": "Resource not found"}
            }
        }
    }
}

swagger = Swagger(app, config=swagger_config, template=swagger_template)

@app.after_request
def after_request(response):
    """Add CORS headers to all responses"""
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response

@app.route('/api/v1/students', methods=['OPTIONS'])
@app.route('/api/v1/students/<student_id>', methods=['OPTIONS'])
@app.route('/api/v1/students/<student_id>/grades', methods=['OPTIONS'])
def handle_options(student_id=None):
    """Handle preflight OPTIONS requests"""
    return '', 204

# IN-MEMORY DATABASE

students_db = {
    "550e8400-e29b-41d4-a716-446655440001": {
        "id": "550e8400-e29b-41d4-a716-446655440001",
        "name": "Alice Banda",
        "email": "alice.banda@university.edu",
        "grades": {"Mathematics": 92, "Physics": 88, "Chemistry": 95},
        "created_at": "2025-01-15T10:30:00Z",
        "updated_at": "2025-01-15T10:30:00Z"
    },
    "550e8400-e29b-41d4-a716-446655440002": {
        "id": "550e8400-e29b-41d4-a716-446655440002",
        "name": "Bob Bwalya",
        "email": "bob.bwalya@university.edu",
        "grades": {"Mathematics": 78, "English": 85, "History": 82},
        "created_at": "2025-01-16T14:20:00Z",
        "updated_at": "2025-01-16T14:20:00Z"
    }
}


# EXCEPTIONS

class APIError(Exception):
    """Base API exception with status code and details"""
    def __init__(self, message, status_code=400, details=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class ValidationError(APIError):
    """Raised when input validation fails"""
    def __init__(self, message, details=None):
        super().__init__(message, status_code=400, details=details)


class NotFoundError(APIError):
    """Raised when a resource is not found"""
    def __init__(self, message="Resource not found"):
        super().__init__(message, status_code=404)


class ConflictError(APIError):
    """Raised when a resource already exists"""
    def __init__(self, message="Resource already exists"):
        super().__init__(message, status_code=409)


# ERROR HANDLERS

@app.errorhandler(APIError)
def handle_api_error(error):
    """Handle custom API errors"""
    response = {
        "success": False,
        "error": error.message
    }
    if error.details:
        response["details"] = error.details
    return jsonify(response), error.status_code


@app.errorhandler(404)
def handle_not_found(error):
    """Handle 404 errors"""
    return jsonify({
        "success": False,
        "error": "Endpoint not found"
    }), 404


@app.errorhandler(405)
def handle_method_not_allowed(error):
    """Handle method not allowed errors"""
    return jsonify({
        "success": False,
        "error": "Method not allowed"
    }), 405


@app.errorhandler(500)
def handle_internal_error(error):
    """Handle internal server errors"""
    return jsonify({
        "success": False,
        "error": "Internal server error"
    }), 500


# VALIDATORS

class Validator:
    """Input validation utilities"""
    
    EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    UUID_REGEX = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.I)
    
    @classmethod
    def validate_email(cls, email):
        """Validate email format"""
        if not email or not cls.EMAIL_REGEX.match(email):
            raise ValidationError("Invalid email format", {"email": "Must be a valid email address"})
        return email.lower().strip()
    
    @classmethod
    def validate_name(cls, name):
        """Validate student name"""
        if not name or not isinstance(name, str):
            raise ValidationError("Name is required", {"name": "Name must be a non-empty string"})
        name = name.strip()
        if len(name) < 2:
            raise ValidationError("Name too short", {"name": "Name must be at least 2 characters"})
        if len(name) > 100:
            raise ValidationError("Name too long", {"name": "Name must not exceed 100 characters"})
        return name
    
    @classmethod
    def validate_grade(cls, grade, field_name="grade"):
        """Validate a single grade value"""
        if grade is None:
            raise ValidationError(f"{field_name} is required")
        try:
            grade = float(grade)
        except (TypeError, ValueError):
            raise ValidationError(f"Invalid {field_name}", {field_name: "Must be a number"})
        if grade < 0 or grade > 100:
            raise ValidationError(f"Invalid {field_name}", {field_name: "Must be between 0 and 100"})
        return round(grade, 2)
    
    @classmethod
    def validate_grades(cls, grades):
        """Validate grades dictionary"""
        if grades is None:
            return {}
        if not isinstance(grades, dict):
            raise ValidationError("Invalid grades format", {"grades": "Must be an object"})
        
        validated = {}
        errors = {}
        for subject, grade in grades.items():
            if not subject or not isinstance(subject, str):
                errors[str(subject)] = "Subject must be a non-empty string"
                continue
            subject = subject.strip()
            if len(subject) > 50:
                errors[subject] = "Subject name too long (max 50 chars)"
                continue
            try:
                validated[subject] = cls.validate_grade(grade, subject)
            except ValidationError as e:
                errors[subject] = str(e.message)
        
        if errors:
            raise ValidationError("Invalid grades", errors)
        return validated
    
    @classmethod
    def validate_uuid(cls, value, field_name="id"):
        """Validate UUID format"""
        if not value or not cls.UUID_REGEX.match(str(value)):
            raise ValidationError(f"Invalid {field_name}", {field_name: "Must be a valid UUID"})
        return str(value).lower()
    
    @classmethod
    def validate_subject(cls, subject):
        """Validate subject name"""
        if not subject or not isinstance(subject, str):
            raise ValidationError("Subject is required", {"subject": "Must be a non-empty string"})
        subject = subject.strip()
        if len(subject) > 50:
            raise ValidationError("Subject too long", {"subject": "Must not exceed 50 characters"})
        return subject


# HELPER FUNCTIONS

def calculate_average(grades):
    """Calculate average grade"""
    if not grades:
        return 0.0
    return round(sum(grades.values()) / len(grades), 2)


def enrich_student(student):
    """Add calculated fields to student data"""
    return {
        **student,
        "average": calculate_average(student.get("grades", {}))
    }


def get_student_or_404(student_id):
    """Get student by ID or raise NotFoundError"""
    student_id = Validator.validate_uuid(student_id, "student_id")
    if student_id not in students_db:
        raise NotFoundError(f"Student with ID '{student_id}' not found")
    return students_db[student_id]


def check_email_unique(email, exclude_id=None):
    """Check if email is unique (excluding a specific student)"""
    email = email.lower()
    for sid, student in students_db.items():
        if student["email"].lower() == email and sid != exclude_id:
            raise ConflictError(f"Email '{email}' is already registered")



# API ENDPOINTS

@app.route('/api/v1/students', methods=['GET'])
def list_students():
    """
    List all students
    ---
    tags:
      - Students
    parameters:
      - name: min_grade
        in: query
        type: number
        required: false
        description: Filter students with average grade >= this value (0–100)
      - name: subject
        in: query
        type: string
        required: false
        description: Filter students who have a grade in this subject
    responses:
      200:
        description: List of students
        schema:
          type: object
          properties:
            success:
              type: boolean
              example: true
            count:
              type: integer
              example: 2
            data:
              type: array
              items:
                $ref: '#/definitions/Student'
      400:
        description: Validation error
        schema:
          $ref: '#/definitions/Error'
    """
    # Get query parameters
    min_grade = request.args.get('min_grade', type=float)
    subject = request.args.get('subject', type=str)
    
    # Validate min_grade if provided
    if min_grade is not None:
        if min_grade < 0 or min_grade > 100:
            raise ValidationError("Invalid min_grade", {"min_grade": "Must be between 0 and 100"})
    
    # Filter and enrich students
    results = []
    for student in students_db.values():
        enriched = enrich_student(student)
        
        # Apply min_grade filter
        if min_grade is not None and enriched["average"] < min_grade:
            continue
        
        # Apply subject filter
        if subject and subject not in student.get("grades", {}):
            continue
        
        results.append(enriched)
    
    # Sort by name
    results.sort(key=lambda s: s["name"])
    
    return jsonify({
        "success": True,
        "data": results,
        "count": len(results)
    }), 200


@app.route('/api/v1/students', methods=['POST'])
def create_student():
    """
    Create a new student
    ---
    tags:
      - Students
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - name
            - email
          properties:
            name:
              type: string
              example: Carol Mwale
            email:
              type: string
              example: carol.mwale@university.edu
            grades:
              type: object
              additionalProperties:
                type: number
              example:
                Mathematics: 90
                Physics: 85
    responses:
      201:
        description: Student created
        schema:
          type: object
          properties:
            success:
              type: boolean
              example: true
            message:
              type: string
              example: Student created successfully
            data:
              $ref: '#/definitions/Student'
      400:
        description: Validation error
        schema:
          $ref: '#/definitions/Error'
      409:
        description: Email already registered
        schema:
          $ref: '#/definitions/Error'
    """
    data = request.get_json()
    if not data:
        raise ValidationError("Request body is required")
    
    # Validate required fields
    name = Validator.validate_name(data.get("name"))
    email = Validator.validate_email(data.get("email"))
    grades = Validator.validate_grades(data.get("grades"))
    
    # Check email uniqueness
    check_email_unique(email)
    
    # Create student
    student_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat() + "Z"
    
    student = {
        "id": student_id,
        "name": name,
        "email": email,
        "grades": grades,
        "created_at": now,
        "updated_at": now
    }
    
    students_db[student_id] = student
    
    return jsonify({
        "success": True,
        "data": enrich_student(student),
        "message": "Student created successfully"
    }), 201


@app.route('/api/v1/students/<student_id>', methods=['GET'])
def get_student(student_id):
    """
    Get a student by ID
    ---
    tags:
      - Students
    parameters:
      - name: student_id
        in: path
        type: string
        required: true
        description: UUID of the student
    responses:
      200:
        description: Student found
        schema:
          type: object
          properties:
            success:
              type: boolean
              example: true
            data:
              $ref: '#/definitions/Student'
      400:
        description: Invalid UUID
        schema:
          $ref: '#/definitions/Error'
      404:
        description: Student not found
        schema:
          $ref: '#/definitions/Error'
    """
    student = get_student_or_404(student_id)
    return jsonify({
        "success": True,
        "data": enrich_student(student)
    }), 200


@app.route('/api/v1/students/<student_id>', methods=['PUT'])
def update_student(student_id):
    """
    Update a student
    ---
    tags:
      - Students
    parameters:
      - name: student_id
        in: path
        type: string
        required: true
        description: UUID of the student
      - in: body
        name: body
        required: true
        schema:
          type: object
          properties:
            name:
              type: string
              example: Alice Banda
            email:
              type: string
              example: alice.banda@university.edu
            grades:
              type: object
              additionalProperties:
                type: number
              example:
                Mathematics: 95
    responses:
      200:
        description: Student updated
        schema:
          type: object
          properties:
            success:
              type: boolean
              example: true
            message:
              type: string
              example: Student updated successfully
            data:
              $ref: '#/definitions/Student'
      400:
        description: Validation error
        schema:
          $ref: '#/definitions/Error'
      404:
        description: Student not found
        schema:
          $ref: '#/definitions/Error'
      409:
        description: Email already registered
        schema:
          $ref: '#/definitions/Error'
    """
    student = get_student_or_404(student_id)
    data = request.get_json()
    
    if not data:
        raise ValidationError("Request body is required")
    
    # Validate and update fields
    if "name" in data:
        student["name"] = Validator.validate_name(data["name"])
    
    if "email" in data:
        email = Validator.validate_email(data["email"])
        check_email_unique(email, exclude_id=student_id)
        student["email"] = email
    
    if "grades" in data:
        student["grades"] = Validator.validate_grades(data["grades"])
    
    student["updated_at"] = datetime.utcnow().isoformat() + "Z"
    
    return jsonify({
        "success": True,
        "data": enrich_student(student),
        "message": "Student updated successfully"
    }), 200


@app.route('/api/v1/students/<student_id>', methods=['DELETE'])
def delete_student(student_id):
    """
    Delete a student
    ---
    tags:
      - Students
    parameters:
      - name: student_id
        in: path
        type: string
        required: true
        description: UUID of the student
    responses:
      200:
        description: Student deleted
        schema:
          type: object
          properties:
            success:
              type: boolean
              example: true
            message:
              type: string
              example: Student 'Alice Banda' deleted successfully
      400:
        description: Invalid UUID
        schema:
          $ref: '#/definitions/Error'
      404:
        description: Student not found
        schema:
          $ref: '#/definitions/Error'
    """
    student = get_student_or_404(student_id)
    del students_db[student_id]
    
    return jsonify({
        "success": True,
        "message": f"Student '{student['name']}' deleted successfully"
    }), 200


@app.route('/api/v1/students/<student_id>/grades', methods=['POST'])
def add_grade(student_id):
    """
    Add or update a grade for a student
    ---
    tags:
      - Grades
    parameters:
      - name: student_id
        in: path
        type: string
        required: true
        description: UUID of the student
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - subject
            - grade
          properties:
            subject:
              type: string
              example: Biology
            grade:
              type: number
              example: 88
    responses:
      201:
        description: Grade added or updated
        schema:
          type: object
          properties:
            success:
              type: boolean
              example: true
            message:
              type: string
              example: Grade for 'Biology' added/updated successfully
            data:
              $ref: '#/definitions/Student'
      400:
        description: Validation error
        schema:
          $ref: '#/definitions/Error'
      404:
        description: Student not found
        schema:
          $ref: '#/definitions/Error'
    """
    student = get_student_or_404(student_id)
    data = request.get_json()
    
    if not data:
        raise ValidationError("Request body is required")
    
    # Validate input
    subject = Validator.validate_subject(data.get("subject"))
    grade = Validator.validate_grade(data.get("grade"))
    
    # Update grades
    student["grades"][subject] = grade
    student["updated_at"] = datetime.utcnow().isoformat() + "Z"
    
    return jsonify({
        "success": True,
        "data": enrich_student(student),
        "message": f"Grade for '{subject}' added/updated successfully"
    }), 201

# HEALTH CHECK CONNECTION

@app.route('/health', methods=['GET'])
def health_check():
    """
    Health check
    ---
    tags:
      - System
    responses:
      200:
        description: API is healthy
        schema:
          type: object
          properties:
            status:
              type: string
              example: healthy
            timestamp:
              type: string
              example: "2025-01-15T10:30:00Z"
    """
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }), 200


@app.route('/', methods=['GET'])
def index():
    """API info endpoint"""
    return jsonify({
        "name": "Student Grades API",
        "version": "1.0.0",
        "endpoints": {
            "list_students": "GET /api/v1/students",
            "create_student": "POST /api/v1/students",
            "get_student": "GET /api/v1/students/:id",
            "update_student": "PUT /api/v1/students/:id",
            "delete_student": "DELETE /api/v1/students/:id",
            "add_grade": "POST /api/v1/students/:id/grades",
            "health": "GET /health"
        }
    }), 200


# MAIN APPLICATION ENTRY POINT

if __name__ == '__main__':
    print("  Student Grades API")
    print("  Server running at http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)
