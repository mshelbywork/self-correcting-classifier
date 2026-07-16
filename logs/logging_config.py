import logging
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent #take me to the files absolute parent's parent path
log_dir = BASE_DIR/"logs"
log_dir.mkdir(parents = True, exist_ok = True) #make dir and parent folders if they don't exist


log_format = logging.Formatter (
    "{asctime} - {filename} - {levelname} - {message}",
    datefmt="%Y-%m-%d %H:%M",
    style="{"
)

#enter .log filename receive a logger object
#console handler: Info log level, file handler: Warning log level
def logger_config (filename: str) -> logging.Logger: 
    logger = logging.getLogger(__name__)

    if logger.handlers:
        return logger

    logger.setLevel ("INFO") #base level
    
    console_handler = logging.StreamHandler ()
    file_handler = logging.FileHandler(log_dir/f'{filename}.logs', mode="a", encoding= "utf-8")

    logger.addHandler (console_handler)
    logger.addHandler (file_handler)


    console_handler.setFormatter (log_format)
    file_handler.setFormatter (log_format)
    file_handler.setLevel("WARNING") # only log warning and higher to file

    return logger



