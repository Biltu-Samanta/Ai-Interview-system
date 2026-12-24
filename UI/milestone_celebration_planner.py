import os
from flask import Blueprint, request, jsonify
import openai

milestone_celebration_bp = Blueprint('milestone_celebration_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@milestone_celebration_bp.route('/celebrate-milestone', methods=['POST'])
def celebrate_milestone():
    data = request.get_json()
    if not data or 'milestone' not in data:
        return jsonify({'error': 'Milestone description required'}), 400
    
    milestone = data['milestone']
    prompt = f"Write an encouraging message and a suggestion on how to celebrate this professional milestone:\n\n{milestone}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are a supportive workplace culture coach who helps professionals celebrate achievements and boost team morale."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    celebration_plan = response.choices[0].message.content.strip()
    return jsonify({'celebration_plan': celebration_plan}), 200
