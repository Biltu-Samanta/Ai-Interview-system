import os
from flask import Blueprint, request, jsonify
import openai

onboarding_plan_bp = Blueprint('onboarding_plan_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@onboarding_plan_bp.route('/generate-onboarding-plan', methods=['POST'])
def generate_onboarding_plan():
    data = request.get_json()
    if not data or 'role_title' not in data or 'department' not in data:
        return jsonify({'error': 'Role title and department required'}), 400
    
    role = data['role_title']
    dept = data['department']
    duration = data.get('duration_weeks', 4)
    
    prompt = f"Create a detailed {duration}-week onboarding plan for a new {role} joining the {dept} department. Include weekly milestones, key learning objectives, and integration tasks."
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert HR professional and talent development specialist."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=600
    )
    
    plan = response.choices[0].message.content.strip()
    return jsonify({'onboarding_plan': plan}), 200