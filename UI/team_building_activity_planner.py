import os
from flask import Blueprint, request, jsonify
import openai

team_building_bp = Blueprint('team_building_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@team_building_bp.route('/team-building-ideas', methods=['POST'])
def team_building_ideas():
    data = request.get_json()
    if not data or 'team_size' not in data or 'vibe' not in data:
        return jsonify({'error': 'Team size and vibe required'}), 400
    
    team_size = data['team_size']
    vibe = data['vibe']
    
    prompt = f"Suggest engaging and creative team building activities for a group size of {team_size} with a {vibe} vibe."
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert corporate culture and employee engagement specialist."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    ideas = response.choices[0].message.content.strip()
    return jsonify({'team_building_ideas': ideas}), 200