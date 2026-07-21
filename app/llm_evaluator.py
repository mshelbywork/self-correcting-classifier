from langgraph.graph import StateGraph, END
from pydantic import ValidationError
from app.schemas import ClassificationSchema, JudgementOutput, Retry_Payload, AppState
from app.setup import llm_setup
from logs.logging_config import logger_config
import asyncio, random, json

logger = logger_config('app')
    

#from setup.py
evaluator_llm, generator_llm = llm_setup()

#retry logic so I don't have to pass retries through AppState
class RetryCounter:
    def __init__ (self, max_retries=3):
        self.attempts = 1
        self.max_retries = max_retries
    
    def increment (self):
        if self.attempts >= self.max_retries:
            raise RuntimeError ("Max retries exceeded")
        self.attempts += 1
        return self.attempts
    
    def reset (self):
        self.attempts = 1
        return self.attempts
    
    @property
    def has_retries_left(self):
        return self.attempts < self.max_retries
    



#handle invalid classification schema
#handle failed evaulation
#take input and generate classification
async def generation_node (state: AppState) -> dict:

    logger.info("Entering generation_node")
    logger.debug("State: %s", state)


    query = state['raw_input']
    error = state.get('validation_error')
    retry_payload = state.get ('retry_payload')

    schema_hint = json.dumps(ClassificationSchema.model_json_schema(), indent=2)

    if error:
        prompt = f"""
The previous classification failed validation.

Error:
{error}

Fix the output and return valid JSON matching this schema exactly:
{schema_hint}


Input:
{query}
"""
    
    elif retry_payload:
        prompt = f"""
The previous classification failed semantic evaluation.
Judgement: {retry_payload['error']}
Previous output: {retry_payload['context']['previous_output']}
Correct the issue and reclassify.

Return JSON only matching this schema:
{schema_hint}

Respond with JSON only. No prose, no markdown code fences.

Input: {query}
"""
        
    else:
        prompt = f'''
your job is to take a raw input and categorize based on the structured output format

{query}
'''
        
        
    #TODO: ChatGroq API bug where validated responses weren't working with structured output    

    #TODO: Move llm retry behavior into setup.py

    #TODO: recurisve call for ValidationError and loop for transient errors?
    last_exception = None
    for attempt in range (3):
        try: 
            logger.info("Calling generator model")
            response = await asyncio.wait_for(generator_llm.ainvoke(prompt), timeout = 20)
        except Exception as e:
            logger.exception("Generation failed (attempt %d/3)",attempt + 1,)
            await asyncio.sleep ((3 ** attempt + 1) + random.random()) #exponential backoff + jitter
            last_exception = e
        else:
            logger.info("generator returned")
            logger.info('leaving generation node')
            if response is None: 
                raise RuntimeError("LLM returned None")
            return {'classification_output':response.model_dump(), 'raw_input': query, 'validation_error': None}
    raise RuntimeError ("Evaluation node failed after 3 attempts") from last_exception

    #TODO: Add after validation node commit changes
    response = await asyncio.wait_for(evaluator_llm.with_structured_output(ClassificationSchema).ainvoke(prompt), timeout = 20)    

#Does generated output follow the classification schema 
#async function for the sleep retries 
val_retries = RetryCounter ()
async def validation_node (state: AppState) -> dict: 
    logger.info("Entering validation_node")
    logger.debug("State: %s", state)


    classification = state['classification_output']
    try:
        validated = Classification Schema.model_validate(classification)
    except ValueError as e:
        if not val_retries.has_retries_left:
            logger.info(f'Max attempts({val_retries}) exceeded')
            raise RuntimeError (f'Validation failed after {val_retries.max_retries} attempts')
        logger.exception (f'validation unsuccessful, attempting retry.\nError: {e}')
        await asyncio.sleep ((2 ** val_retries.attempts) + random.random()) #exponential backoff + jitter
        val_retries.increment()
        return {'validation_error': str(e)}
    else:
        logger.info (f'valiation successful after {val_retries.attempts} attempts, exiting validation node')
        val_retries.reset ()
        return {'classification_output':validated.model_dump(), 'validation_error': None}

    

#Route to eval node or back to generation node
def val_router (state: AppState) ->str:

    if state.get('validation_error'):
        logger.info("Validation failed -> generation")
        return 'invalid'
    logger.info("Validation passed -> evaluation")
    return 'valid' 


async def evaluation_node (state: AppState) -> dict:
    logger.info("Entering evaluation_node")
    logger.debug("State: %s", state)


    output = state['classification_output']
    raw_input =state['raw_input']
    if state.get("retry_count", 0) > 0:
        eval_prompt = f"""
You are judging a reclassification attempt.

Original input: {raw_input}
New classification_output: {output}
Previous judgement (for context): {state.get('retry_payload', {}).get('error')}

Respond with:
- semantic_accuracy (bool)
- confidence (0-1 float)
- error_type (string or null)
- reason (MAX 200 characters, concise)
"""

    else:
        eval_prompt = f"""
You are tasked with judging the semantic quality of a given prompt.

This is the original product label: {raw_input}
This is the classification_output: {output}

Respond with:
- semantic_accuracy (bool)
- confidence (0-1 float)
- error_type (string or null)
- reason (MAX 200 characters, concise)
"""
        
    #TODO: Move retry behavior into llm_setup.py
    last_exception = None
    for attempt in range (3):
        try: 
            logger.info("Calling evaluator model")
            response = await asyncio.wait_for(evaluator_llm.with_structured_output(JudgementOutput).ainvoke(eval_prompt), timeout=20)
        except Exception as e:
            logger.exception("Evaluation failed (attempt %d/3)",attempt + 1,)
            await asyncio.sleep ((3 ** attempt + 1) + random.random()) #exponential backoff + jitter
            last_exception = e
        else:
            if response is None: 
                raise RuntimeError("LLM returned None")
            logger.info ('evaluation successful')
            return {'judgement_output': response.model_dump()}

    raise RuntimeError ("Evaluation node failed after 3 attempts") from last_exception





def decision_router (state: AppState) -> str:
    logger.info("Entering decision_node")
    logger.debug("State: %s", state)

    error_type = state['judgement_output']['error_type']
    retry_counter = state.get('retry_count', 0)
    

    #couple of if's, retry counter, attempted list
    if retry_counter > 2:
        logger.info(f'two full retries, flagging for review')
        return 'flag HITL'
    
    if error_type == 'wrong_category' or error_type == 'wrong_subcategory':
        
        counter = len(state.get("attempts", []))
        logger.info('classification rejected')
        logger.debug ('error_type: %s', error_type)
        
        return 'retry'
    

    if error_type == 'ambiguous' or error_type == 'missing_information':
        return 'flag HITL'
    
    logger.info('classification accepted')
    return 'accept'



def build_retry (state: AppState) -> dict:


    retry_payload = {
        "context": {
            "input": state.get("raw_input"),
            "previous_output": state.get("classification_output"),
        },
        "error": state.get("judgement_output", {}),
        "retry_count": state.get("retry_count", 0),
    }
    attempts_list = list(state.get("attempts", []))
    
    attempts_list.append({
    "output": state.get("classification_output"),
    "error": state.get("judgement_output"),
})
    
    return {'retry_payload':retry_payload, 'attempts': attempts_list, 'retry_count': len(attempts_list) }



graph = StateGraph(AppState)


#TODO: add keyword enrichment and product descriptions 
#nodes
graph.add_node('generation', generation_node)
graph.add_node('validation', validation_node)
graph.add_node('eval', evaluation_node)
graph.add_node('retry node', build_retry)

#App Start
graph.set_entry_point ('generation')

#state transportation avenues
graph.add_edge ('generation', 'validation')
graph.add_edge ('retry node', 'generation')

graph.add_conditional_edges(
    'validation',
    val_router,
    {
        'valid': 'eval',
        'invalid': 'generation'
    }

)

graph.add_conditional_edges(
    'eval',
    decision_router,
    {
        'accept': END,
        'retry': 'retry node',
        'flag HITL': END, #TODO: HITL review is stored in a CSV that is to be sent to excel.
    }

)

# Build Graph
app = graph.compile()
