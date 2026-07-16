from app.llm_evaluator import app
#from google_sheets.GS import get_products
from logs.logging_config import logger_config
import asyncio

logger = logger_config('app')

#from google spreadsheet
#prod_descriptions = get_products()

#for products in prod_descriptions[1:]:
    #print (app.ainvoke(products))
    #pass


    #import error seems to be too vague. I don't know if I'm having an issue running the
    #program or there is some other error that prevents the program from running.

async def main ():
    response = await app.ainvoke({'raw_input': 'Gold Hoop Earrings'})
    logger.info (response)

asyncio.run (main())
