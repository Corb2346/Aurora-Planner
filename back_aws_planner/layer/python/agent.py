"""
agent.py — Lambda Layer version

Adapted from back/agent.py for use in AWS Lambda.

Key differences from the original:
- No os.environ / boto3 / dotenv calls. Secret injection is done by shared_init.py.
- parse_task_prompt(prompt, gemini_api_key) receives the API key as an explicit parameter
  instead of reading GEMINI_API_KEY from the environment.
- The Gemini client is created inside parse_task_prompt on every call; this avoids any
  module-level side-effects and lets the Lambda handler control when the client is built.
  (The handler may cache the client itself if desired, but that is outside this module's
  responsibility.)
"""

from datetime import datetime
from typing import Optional

from google import genai
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Pydantic schema for the structured Gemini response
# ---------------------------------------------------------------------------

class TaskExtraction(BaseModel):
    title: str = Field(description="El título corto y descriptivo de la actividad")
    start_time: str = Field(
        description="La fecha y hora de inicio calculada de la actividad en formato ISO 8601 "
                    "(ej. 2026-04-30T15:00:00)"
    )
    end_time: str = Field(
        description="La fecha y hora de fin calculada de la actividad en formato ISO 8601"
    )
    notes: Optional[str] = Field(
        default=None,
        description="Notas adicionales, detalles o contexto extraído",
    )
    is_fixed: bool = Field(
        default=False,
        description="True si la actividad tiene una hora estricta inamovible, False si es flexible",
    )
    priority: int = Field(
        default=3,
        description="Prioridad del 1 al 5, donde 1 es máxima prioridad y 5 es mínima",
    )
    prep_time_mins: int = Field(
        default=0,
        description="Minutos estimados ANTES de la actividad (ej. traslados, preparación)",
    )
    wrap_up_time_mins: int = Field(
        default=0,
        description="Minutos estimados DESPUÉS de la actividad (ej. regaderas, feedback)",
    )


# ---------------------------------------------------------------------------
# Main function
# ---------------------------------------------------------------------------

def parse_task_prompt(prompt: str, gemini_api_key: str) -> dict:
    """Use Gemini to parse a free-text task description into a structured dict.

    Parameters
    ----------
    prompt:
        The user's natural-language task description.
    gemini_api_key:
        The Google Gemini API key, injected by the caller (typically retrieved
        from AWS Secrets Manager via shared_init.get_secrets()).

    Returns
    -------
    dict
        A dictionary whose keys match the fields of TaskExtraction / TaskCreate.

    Raises
    ------
    ValueError
        If *gemini_api_key* is empty or falsy.
    RuntimeError
        If the Gemini client cannot be initialised or the API call fails.
    """
    if not gemini_api_key:
        raise ValueError(
            "GEMINI_API_KEY no está disponible. "
            "Asegúrate de que el secreto esté configurado en Secrets Manager."
        )

    try:
        client = genai.Client(api_key=gemini_api_key)
    except Exception as e:
        raise RuntimeError(f"No se pudo inicializar el cliente Gemini: {e}") from e

    current_dt = datetime.now().astimezone()
    offset_str = current_dt.strftime("%z")
    offset_formatted = f"{offset_str[:3]}:{offset_str[3:]}"  # e.g. -06:00
    current_context = current_dt.strftime("%A, %d de %B de %Y, a las %H:%M:%S")

    system_instruction = f"""
    Eres el asistente central de Aurora Intelligence, una agenda premium y moderna.
    Tu objetivo es extraer información de las tareas que el usuario ingresa de forma natural y estructurarlas estrictamente.
    
    INFORMACIÓN DE CONTEXTO IMPORTANTE:
    El momento actual exacto del usuario es: {current_context}
    La zona horaria local del usuario tiene un offset de: {offset_formatted}
    Usa esta fecha y hora como base para calcular cualquier referencia relativa (ej. "mañana", "en dos horas", "el próximo lunes").
    
    REGLAS CRÍTICAS DE FECHAS:
    1. Calcula exactamente el start_time y end_time como ISO 8601 datetimes strings.
    2. DEBES incluir siempre el offset de la zona horaria al final del string (ej. "2026-04-30T15:00:00{offset_formatted}"). Nunca devuelvas "Z" ni un datetime sin offset.
    3. Si no se especifica duración, asume 1 hora por defecto.
    4. Si se mencionan traslados o preparación, asígnalos a prep_time_mins.
    5. Si se mencionan tiempos posteriores o cool-down, asígnalos a wrap_up_time_mins.
    6. Deduce la prioridad (1-5) según el tono (ej. "urgente", "crítico" = 1 o 2). Si no, usa 3.
    """

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config={
                "system_instruction": system_instruction,
                "response_mime_type": "application/json",
                "response_schema": TaskExtraction,
                "temperature": 0.1,
            },
        )
    except Exception as e:
        raise RuntimeError(f"Error al llamar a la API de Gemini: {e}") from e

    import json
    return json.loads(response.text)
