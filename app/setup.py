# Intialize the chat models
# Thinking about passing through eval and generator model names as kwargs

import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq


#return chat model
def llm_setup (
        api_path: str ='GROQ_API_KEY',  
        generator_model: str = 'llama-3.1-8b-instant',
        evaluator_model: str = 'openai/gpt-oss-120b'
) -> ChatGroq:
    


    load_dotenv() #api key expires 5/20/26
    API_KEY = os.environ.get(api_path)

    if not API_KEY:
        raise EnvironmentError ('API key .env variable not found')
    

    generator_llm = ChatGroq(
        model_name=generator_model,
        api_key=API_KEY,
        temperature = 1.0
    )
    evaluator_llm = ChatGroq(
        model_name=evaluator_model,
        api_key=API_KEY,
        temperature = 0.8
    )

#TODO: Add test to make sure LLMs are online
    try:
        generator_llm.invoke('test')
        
    except Exception as e:
        raise RuntimeError(f'Initialization error \n Check api expiration \n Error message: {e}')
    

    
    return evaluator_llm, generator_llm

