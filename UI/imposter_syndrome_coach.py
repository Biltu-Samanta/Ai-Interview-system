import os
from flask import Blueprint, request, jsonify
import openai

imposter_syndrome_bp = Blueprint('imposter_syndrome_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@imposter_syndrome_bp.route('/imposter-syndrome-advice', methods=['POST'])
def imposter_syndrome_advice():
    data = request.get_json()
    if not data or 'situation' not in data:
        return jsonify({'error': 'Situation description required'}), 400
    
    situation = data['situation']
    prompt = f"Provide encouraging coaching and objective reframing for this professional situation involving self-doubt or imposter syndrome:\n\n{situation}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an empowering executive coach specializing in helping professionals overcome imposter syndrome and build lasting confidence."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    advice = response.choices[0].message.content.strip()
    return jsonify({'coaching_advice': advice}), 200
