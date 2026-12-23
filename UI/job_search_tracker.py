import os
from flask import Blueprint, request, jsonify
import openai

job_search_tracker_bp = Blueprint('job_search_tracker_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@job_search_tracker_bp.route('/job-search-tracker', methods=['POST'])
def job_search_tracker():
    data = request.get_json()
    if not data or 'applications' not in data:
        return jsonify({'error': 'Applications list required'}), 400
    
    applications = data['applications']
    prompt = f"Analyze this job search application pipeline and provide actionable strategic recommendations to improve interview conversion rates:\n\n{applications}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert career strategist helping candidates optimize their job search pipeline."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    strategy = response.choices[0].message.content.strip()
    return jsonify({'strategy': strategy}), 200
