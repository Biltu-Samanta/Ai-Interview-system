import os
from flask import Blueprint, request, jsonify
import openai

habit_optimizer_bp = Blueprint('habit_optimizer_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@habit_optimizer_bp.route('/optimize-habits', methods=['POST'])
def optimize_habits():
    data = request.get_json()
    if not data or 'habits_description' not in data:
        return jsonify({'error': 'Habits description required'}), 400
    
    habits = data['habits_description']
    prompt = f"Analyze these daily professional habits and provide actionable optimization advice:\n\n{habits}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert productivity coach specializing in daily routine optimization and habit formation."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    advice = response.choices[0].message.content.strip()
    return jsonify({'habit_advice': advice}), 200