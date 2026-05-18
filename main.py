from llm_evaluator import app
from GS import get_products

#from google spreadsheet
prod_descriptions = get_products()

for products in prod_descriptions[1:]:
    #print (app.ainvoke(products))
    pass


    #import error seems to be too vague. I don't know if I'm having an issue running the
    #program or there is some other error that prevents the program from running.



    
