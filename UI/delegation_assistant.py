import os
from flask import Blueprint, request, jsonify
import openai

delegation_bp = Blueprint('delegation_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@delegation_bp.route('/delegate-task', methods=['POST'])
def delegate_task():
    data = request.get_json()
    if not data or 'task_description' not in data or 'team_members' not in data:
        return jsonify({'error': 'Task description and team members required'}), 400
    
    task = data['task_description']
    members = data['team_members']
    
    prompt = f"Recommend how to delegate this task:\n\n{task}\n\nAmong these team members and their skills:\n\n{members}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert engineering manager specializing in effective task delegation and team capacity building."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    delegation_advice = response.choices[0].message.content.strip()
    return jsonify({'delegation_advice': delegation_advice}), 200
