from pymongo import MongoClient

def getConnection():
    client = MongoClient("mongodb+srv://pedro:***SENHA-REMOVIDA***@cluster0.83zii.mongodb.net/")
    db = client['usuarios']
    
    return db