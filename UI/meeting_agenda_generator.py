import os
from flask import Blueprint, request, jsonify
import openai

meeting_agenda_bp = Blueprint('meeting_agenda_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@meeting_agenda_bp.route('/generate-meeting-agenda', methods=['POST'])
def generate_meeting_agenda():
    data = request.get_json()
    if not data or 'meeting_topic' not in data:
        return jsonify({'error': 'Meeting topic required'}), 400
    
    topic = data['meeting_topic']
    prompt = f"Create a structured, timed meeting agenda for the following topic: {topic}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an efficient professional meeting facilitator creating clear and structured agendas."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    agenda = response.choices[0].message.content.strip()
    return jsonify({'meeting_agenda': agenda}), 200