import os
from flask import Blueprint, request, jsonify
import openai

side_project_validator_bp = Blueprint('side_project_validator_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@side_project_validator_bp.route('/validate-project', methods=['POST'])
def validate_project():
    data = request.get_json()
    if not data or 'project_idea' not in data:
        return jsonify({'error': 'Project idea required'}), 400
    
    idea = data['project_idea']
    prompt = f"Evaluate this side project idea for viability, market demand, monetization potential, and technical feasibility:\n\n{idea}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an experienced venture capitalist and tech entrepreneur providing candid project feedback."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    evaluation = response.choices[0].message.content.strip()
    return jsonify({'project_evaluation': evaluation}), 200