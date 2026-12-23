import os
from flask import Blueprint, request, jsonify
import openai

portfolio_bp = Blueprint('portfolio_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@portfolio_bp.route('/review-portfolio', methods=['POST'])
def review_portfolio():
    data = request.get_json()
    if not data or 'portfolio' not in data:
        return jsonify({'error': 'Portfolio details required'}), 400
    
    portfolio = data['portfolio']
    prompt = 'Review this professional portfolio:\n\n' + portfolio
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert technical recruiter and portfolio reviewer. Provide constructive feedback and improvement tips."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=500
    )
    
    feedback = response.choices[0].message.content.strip()
    return jsonify({'feedback': feedback}), 200