import os
from flask import Blueprint, request, jsonify
import openai

job_application_tracker_bp = Blueprint('job_application_tracker_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@job_application_tracker_bp.route('/application-tracker-strategy', methods=['POST'])
def application_tracker_strategy():
    data = request.get_json()
    if not data or 'active_applications' not in data:
        return jsonify({'error': 'Active applications summary required'}), 400
    
    summary = data['active_applications']
    prompt = f"Provide a structured tracking workflow and organization strategy for these active job applications:\n\n{summary}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert career organization coach specializing in job pipeline management and application tracking strategies."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    strategy = response.choices[0].message.content.strip()
    return jsonify({'application_strategy': strategy}), 200