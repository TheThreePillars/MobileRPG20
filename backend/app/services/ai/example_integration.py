"""
Example Integration: Token Budget Manager with OpenAI API

Demonstrates how to integrate TokenBudgetManager with actual API endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
import openai

from app.db.database import get_db
from app.services.ai.token_budget import get_budget_manager
from app.core.config import settings


# Pydantic models
class Message(BaseModel):
    role: str
    content: str


class NarrateRequest(BaseModel):
    messages: List[Message]
    session_id: str
    max_tokens: int = 800
    model: str = 'gpt-4o-mini'


class NarrateResponse(BaseModel):
    narration: str
    tokens_used: int
    tokens_remaining: int


# Router
router = APIRouter(prefix='/api/ai', tags=['AI'])


@router.post('/narrate', response_model=NarrateResponse)
async def narrate_action(
    request: NarrateRequest,
    db: Session = Depends(get_db)
):
    """
    Generate DM narration using OpenAI API with token budget enforcement.

    Steps:
    1. Estimate tokens needed
    2. Check budget
    3. Make API call
    4. Record actual usage
    5. Return response
    """
    manager = get_budget_manager(db)

    # Convert Pydantic models to dicts
    messages = [msg.model_dump() for msg in request.messages]

    # Step 1: Estimate tokens
    estimate = manager.estimate_request_tokens(
        messages=messages,
        max_completion_tokens=request.max_tokens,
        model=request.model
    )

    print(f"Estimated tokens: {estimate['total']:,} (input: {estimate['input']}, output: {estimate['estimated_output']})")

    # Step 2: Check budget
    can_proceed, budget_message = manager.can_make_request(
        estimate['total'],
        model=request.model
    )

    if not can_proceed:
        raise HTTPException(
            status_code=429,  # Too Many Requests
            detail={
                'error': 'Token budget exceeded',
                'message': budget_message,
                'estimated_tokens': estimate['total']
            }
        )

    # Step 3: Make API call
    try:
        client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)

        response = client.chat.completions.create(
            model=request.model,
            messages=messages,
            max_tokens=request.max_tokens,
            temperature=0.7,
            top_p=0.9
        )

        # Extract response
        narration = response.choices[0].message.content
        actual_input_tokens = response.usage.prompt_tokens
        actual_output_tokens = response.usage.completion_tokens

        # Step 4: Record actual usage
        manager.record_usage(
            input_tokens=actual_input_tokens,
            output_tokens=actual_output_tokens,
            model=request.model,
            request_metadata={
                'session_id': request.session_id,
                'endpoint': '/api/ai/narrate'
            }
        )

        # Step 5: Return response
        remaining = manager.get_remaining_tokens(request.model)

        return NarrateResponse(
            narration=narration,
            tokens_used=actual_input_tokens + actual_output_tokens,
            tokens_remaining=remaining
        )

    except openai.APIError as e:
        raise HTTPException(
            status_code=500,
            detail=f"OpenAI API error: {str(e)}"
        )


@router.get('/budget/stats')
async def get_budget_stats(db: Session = Depends(get_db)):
    """
    Get current token budget statistics.

    Returns usage for mini and premium models.
    """
    manager = get_budget_manager(db)
    return manager.get_usage_stats()


@router.get('/budget/history')
async def get_budget_history(
    days: int = 7,
    db: Session = Depends(get_db)
):
    """
    Get historical token usage for the last N days.
    """
    manager = get_budget_manager(db)
    return {
        'history': manager.get_historical_usage(days=days)
    }


# WebSocket integration example
async def handle_websocket_narration(
    websocket,
    message: dict,
    db: Session
):
    """
    Handle narration request via WebSocket with token budget checking.

    Usage in websocket handler:
        if message['type'] == 'narrate':
            await handle_websocket_narration(websocket, message, db)
    """
    manager = get_budget_manager(db)

    # Extract data
    messages = message.get('messages', [])
    max_tokens = message.get('max_tokens', 800)
    model = message.get('model', 'gpt-4o-mini')

    # Estimate tokens
    estimate = manager.estimate_request_tokens(
        messages=messages,
        max_completion_tokens=max_tokens,
        model=model
    )

    # Check budget
    can_proceed, budget_message = manager.can_make_request(
        estimate['total'],
        model=model
    )

    if not can_proceed:
        # Send error to client
        await websocket.send_json({
            'type': 'error',
            'error': 'budget_exceeded',
            'message': budget_message,
            'estimated_tokens': estimate['total']
        })
        return

    # Make API call
    try:
        client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)

        response = client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=0.7
        )

        narration = response.choices[0].message.content

        # Record usage
        manager.record_usage(
            input_tokens=response.usage.prompt_tokens,
            output_tokens=response.usage.completion_tokens,
            model=model,
            request_metadata={
                'session_id': message.get('session_id'),
                'type': 'websocket'
            }
        )

        # Send success response
        remaining = manager.get_remaining_tokens(model)

        await websocket.send_json({
            'type': 'narration',
            'narration': narration,
            'tokens_used': response.usage.total_tokens,
            'tokens_remaining': remaining
        })

    except openai.APIError as e:
        await websocket.send_json({
            'type': 'error',
            'error': 'api_error',
            'message': str(e)
        })


# Streaming response example
async def stream_narration_with_budget(
    messages: List[dict],
    max_tokens: int,
    model: str,
    db: Session
):
    """
    Stream OpenAI response with token budget checking.

    Yields chunks of narration text.
    """
    manager = get_budget_manager(db)

    # Estimate tokens
    estimate = manager.estimate_request_tokens(
        messages=messages,
        max_completion_tokens=max_tokens,
        model=model
    )

    # Check budget
    can_proceed, budget_message = manager.can_make_request(
        estimate['total'],
        model=model
    )

    if not can_proceed:
        yield f"ERROR: {budget_message}"
        return

    # Stream response
    client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)

    stream = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=max_tokens,
        stream=True
    )

    full_response = ""

    for chunk in stream:
        if chunk.choices[0].delta.content:
            content = chunk.choices[0].delta.content
            full_response += content
            yield content

    # Estimate actual usage (since streaming doesn't return usage)
    input_tokens = manager.estimate_messages_tokens(messages, model)
    output_tokens = manager.estimate_tokens(full_response, model)

    # Record usage
    manager.record_usage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        model=model,
        request_metadata={'streaming': True}
    )


# Usage in FastAPI endpoint with streaming
@router.post('/narrate/stream')
async def narrate_streaming(
    request: NarrateRequest,
    db: Session = Depends(get_db)
):
    """
    Stream narration response with token budget enforcement.

    Returns:
        StreamingResponse with text chunks
    """
    from fastapi.responses import StreamingResponse

    messages = [msg.model_dump() for msg in request.messages]

    return StreamingResponse(
        stream_narration_with_budget(
            messages=messages,
            max_tokens=request.max_tokens,
            model=request.model,
            db=db
        ),
        media_type='text/plain'
    )


# Batch processing example
async def process_batch_with_budget(
    requests: List[NarrateRequest],
    db: Session
):
    """
    Process multiple narration requests with budget checking.

    Returns:
        List of results, skipping requests that exceed budget
    """
    manager = get_budget_manager(db)
    results = []

    for req in requests:
        messages = [msg.model_dump() for msg in req.messages]

        # Check budget for each request
        estimate = manager.estimate_request_tokens(
            messages=messages,
            max_completion_tokens=req.max_tokens,
            model=req.model
        )

        can_proceed, budget_message = manager.can_make_request(
            estimate['total'],
            model=req.model
        )

        if not can_proceed:
            results.append({
                'session_id': req.session_id,
                'success': False,
                'error': budget_message
            })
            continue

        # Process request
        try:
            client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)

            response = client.chat.completions.create(
                model=req.model,
                messages=messages,
                max_tokens=req.max_tokens
            )

            # Record usage
            manager.record_usage(
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                model=req.model,
                request_metadata={'session_id': req.session_id}
            )

            results.append({
                'session_id': req.session_id,
                'success': True,
                'narration': response.choices[0].message.content,
                'tokens_used': response.usage.total_tokens
            })

        except Exception as e:
            results.append({
                'session_id': req.session_id,
                'success': False,
                'error': str(e)
            })

    return results


if __name__ == '__main__':
    print("Token Budget Manager Integration Examples")
    print("=" * 60)
    print("\nThis file contains integration examples for:")
    print("- REST API endpoints")
    print("- WebSocket handlers")
    print("- Streaming responses")
    print("- Batch processing")
    print("\nSee README_TOKEN_BUDGET.md for documentation.")
