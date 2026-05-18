import gspread
from google.oauth2.service_account import Credentials
import pandas as pd

scope = ['https://www.googleapis.com/auth/spreadsheets']
creds = Credentials.from_service_account_file ('sheets_credentials.json', scopes = scope)
client = gspread.authorize(creds)


def get_products ():
    sheet_id = '1Q5XXQEqhrQyPNk7k_IVkGt7LzMczrI6t7LZiq1ZJyAw'
    sheet = client.open_by_key (sheet_id)


    worksheetlist = sheet.worksheets() #list of worksheets: name + index

    ecom_sheet = sheet.get_worksheet(1)

    descriptions = ecom_sheet.col_values(2)

    return descriptions





