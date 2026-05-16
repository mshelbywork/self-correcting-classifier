from langgraph.graph import StateGraph, END
from schemas import ClassificationSchema, JudgementOutput, Retry_Payload, State
from setup import llm_setup

#from setup.py

evaluator_llm, generator_llm = llm_setup()

#take input and generate classification
def generation_node (state: dict) -> dict:
    query = state['raw_input']
    error = state.get('validation_error')
    if error:
        prompt = f"""
The previous classification failed validation.

Error:
{error}

Fix the output and return valid structured data.

Input:
{query}
"""
        
    else:
        prompt = f'''
your job is to take a raw input and categorize based on the structured output format

{query}
'''
    response = generator_llm.with_structured_output(ClassificationSchema).invoke(prompt)
    response = response.model_dump()
    


    return {'classification_output':response, 'raw_input': query, 'validation_error': None}

#Does generated output follow the classification schema 
def validation_node (state:dict) -> dict: 
    classification = state['classification_output']
    try:
        validated = ClassificationSchema.model_validate(classification)
        return {'classification_output':validated.model_dump(), 'validation_error': None}
    except ValueError as e:
        return {'validation_error': str(e)}

#Route to generation or eval node
def val_router (state:dict) ->str:
    if state.get('validation_error'):
        return 'invalid'
    return 'valid'


def evaluation_node (state:dict) -> dict:
    output = state['classification_output']
    raw_input =state['raw_input']
    if state['retry_count']:
        eval_prompt = f'''
The previous evaluation failed.

Error Details:
{state['retry_payload']}

Using the error information above, regenerate the output and correct the issues identified.

Return the result in the required structured format only.
        '''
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

    response = evaluator_llm.with_structured_output(JudgementOutput).invoke(eval_prompt)
    
    return {'judgement_output': response.model_dump()}




def decision_router (state:dict) -> str:
    error_type = state['judgement_output']['error_type']
    retry_counter = state['retry_count']

    #couple of if's, retry counter, attempted list
    if retry_counter > 2:
        return 'flag HITL'
    
    if error_type == 'wrong_category' or error_type == 'wrong_subcategory':
        
        counter = len(state.get("attempts", []))
        
        
        return 'retry'
    

    if error_type == 'ambiguous' or error_type == 'missing_information':
        return 'flag HITL'
    

    return 'accept'



def build_retry (state: dict) -> dict:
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



graph = StateGraph(State)

# Nodes
graph.add_node("generation_node", generation_node)
graph.add_node("validation", validation_node)
graph.add_node("evaluation_node", evaluation_node)
graph.add_node("retry", build_retry)

# Entry point
graph.set_entry_point("generation_node")

# Core flow
graph.add_edge("generation_node", "validation")


# Validation routing
graph.add_conditional_edges(
    "validation",
    val_router,  # function returns string labels
    {
        "valid": "evaluation_node",
        "invalid": "generation_node",
    }
)

# Evaluation flow

# Decision routing
graph.add_conditional_edges(
    "evaluation_node",
    decision_router,
    {
        "accept": END,
        "retry": "retry",
        "flag HITL": END #TODO
    }
)

# Retry loops back
graph.add_edge("evaluation_node", "retry")




if __name__ == '__main__':
    # Build Graph
    app = graph.compile()

    # Example input: {'raw_input':'Jessica Simpson Lexa Cold-Shoulder Top Black'}
