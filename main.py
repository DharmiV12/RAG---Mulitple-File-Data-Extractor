from fastapi import FastAPI, File, UploadFile, BackgroundTasks, Depends, HTTPException
from pathlib import Path
from utils import *
from databse import SessionLocal, engine
from sqlalchemy.orm import Session
from db_models import Instance, Documents, Status, DocType
from models import InstanceResponse
from dotenv import load_dotenv
import os
import json
from groq import Groq
from db_models import Base
from langchain_community.embeddings import HuggingFaceEmbeddings
import logging

load_dotenv()

Base.metadata.create_all(bind=engine)

API_KEY = os.getenv("GROQ_API_KEY")

grog_client = Groq(api_key=API_KEY)

embedding = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

logging.basicConfig(
    level=logging.INFO,
    filename="documents.log",
    filemode="a",
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)

handler = logging.FileHandler("documents.log")

formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
handler.setFormatter(formatter)
logger.addHandler(handler)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

app = FastAPI()

@app.post('/create-instance/')
def instance_creation_withdata(collection_name:str, background_tasks: BackgroundTasks, files: list[UploadFile] = File(...),
                               db: Session = Depends(get_db)):
    
    logging.info(f"Collection: {collection_name} creation started...")
    
    print("List of files: ", files, "\n\n")

    length = len(files)
    print("Length of files: ", length, "\n\n")
    
    if db.query(Instance).filter(Instance.name == collection_name).first():
        raise HTTPException(status_code=404, detail="Instance name is already exist, enter different instance name")

    instance_data = Instance(name=collection_name, status=Status.IN_PROGRESS, no_of_docs= length)

    db.add(instance_data)
    db.commit()
    db.refresh(instance_data)

    logging.info(f"{instance_data.id}: {collection_name} added in Instance tabel")

    instance_data_id = instance_data.id

    base_directory = Path("Uploaded")

    PDF_UPLOAD = base_directory / "PDFs"

    PDF_UPLOAD.mkdir(parents=True, exist_ok=True)

    for file in files:

        pdf_file = files_validation(file, file.filename)

        file_name = pdf_file.filename

        pdf_filepath = PDF_UPLOAD / file_name

        with open(pdf_filepath, "wb") as f:
            f.write(file.file.read())

        logging.info("File successfully saved in folder")

        background_tasks.add_task(data_extraction, pdf_filepath, collection_name, instance_data_id, file_name, length)

    msg = {'Instace Id':instance_data.id,
           'Instance name':instance_data.name,
           'Instance message': 'Instance created successfully.'
           }
    
    logging.info(f"{collection_name}'s all {length} documents processed and stored in vector database")

    logging.info("Instance created successfully")

    return msg


def data_extraction(pdf_filepath, collection_name, instance_data_id, file_name, length):

    logging.info("Background task started...")

    db = SessionLocal()

    try:
   
        doc_data = Documents(name=file_name, instance_id=instance_data_id, doc_type=DocType.PDF, status=Status.IN_PROGRESS)

        db.add(doc_data)
        db.commit()
        db.refresh(doc_data)

        logging.info(f"ID: {doc_data.id}'s details added into Documents table")
        
        doc_data_id = doc_data.id
        print("Doc id: ", doc_data_id, "\n\n")
        
        extracted_text = extract_text(pdf_filepath, file_name)

        chunks = chunk_text(extracted_text, file_name)

        vectore_store = vectores_store(collection_name=collection_name, chunks=chunks, embedding=embedding, file_name=file_name)

        doc_data.status = Status.COMPLETED
        db.commit()

        logging.info(f"ID: {doc_data_id}'s status updated, INPROGRESS to COMPLETED")      

        q1 = db.query(Documents).filter(instance_data_id == Documents.instance_id).filter(Documents.status == Status.COMPLETED).count()

        print("q1 result: ", q1, "\n\n")

        if q1 == length:
            instance = db.query(Instance).filter(Instance.id == instance_data_id).first()
            instance.status = Status.COMPLETED
            db.commit()

            logging.info(f"ID: {instance.id}'s status updated, INPROGRESS to COMPLETED")

        logging.info(f"ID: {doc_data_id} processed successfully")

    except Exception as e:

        print("Exception: ", e)

        logging.error(f"During data processing, Error '{e}' came")

        instance = db.query(Instance).filter(Instance.id == instance_data_id).first()

        instance.status = Status.FAILED

        db.commit()

        logging.info(f"ID: {instance.id}'s status updated, from INPROGRESS to FAILED")

        doc_data = db.query(Documents).filter(Documents.instance_id == instance_data_id).all()

        for doc in doc_data:
            doc.status = Status.FAILED

        db.commit()

        logging.info(f"ID: {doc_data_id}'s status updated, from INPROGRESS to FAILED")


@app.get('/get-instance/', response_model=InstanceResponse)
def get_instance(instance_id: int, db: Session = Depends(get_db)):

    try:

        print("Instace id ", instance_id)

        instance_data = db.query(Instance).filter(Instance.id == instance_id).first()

        if not instance_data :
            raise HTTPException(status_code=404, detail="Instance id is not valid")          
        
        print(f"Instance id {instance_id} fetched successfully")

        logging.info(f"Instance id {instance_id}'s data fetched successfully")
    
        return instance_data
    
    except Exception as e:
        print(f"Error during showing instance id {instance_id}'s data")

        logging.warning(f"Error in showing data. Erro: {e}")

        return f"Error in showing instance id {instance_id}'s data"


@app.post('/query/')
def query(instance_id: int, query:str, db: Session = Depends(get_db)):

    try:

        name_query = db.query(Instance).filter(Instance.id == instance_id).first()

        collection_name = name_query.name

        print("Collection name: ", collection_name, "\n\n")

        result = query_vectore_store(query=query, collection_name=collection_name, embedding=embedding)

        system_msg = f""" You are a helpful assitant. Answer the question in below result.
                        context: {result}
                        - If you found result from same source then it gives together and withthat also return source name.
                        - If asked details are in document then it return same as prsent in document, don't analyze from another detail and don't change it.. 
                        - Return response in JSON formate.
                        
                        Question: {query}
                        """

        response = grog_client.chat.completions.create(
            model="meta-llama/llama-4-maverick-17b-128e-instruct",
            messages=[
                {
                    "role": "user",
                    "content": system_msg,
                },
            ],
            temperature=0.5,
            response_format={"type": "json_object"}
        )

        print("Response: ", response, '\n\n')

        ai_msg = json.loads(response.choices[0].message.content)

        print("AI msg: ", ai_msg, "\n\n")

        return {
            "instance id":instance_id,
            "instance name": collection_name,
            "query": query,
            "response": ai_msg
        }
    
    except Exception as e:
        print(f"Error during fetching documents")

        logging.warning(f"Error in fetching documents to get response")

        return f"Error in fetching query realted documents to show the response"


@app.delete('/instance_id/')
def delete_instance(instance_id: int, db: Session = Depends(get_db)):

    try:

        print("Instane id: ", instance_id)

        doc_data = db.query(Documents).filter(Documents.instance_id == instance_id).all()

        print("Doc data: ", doc_data)
        
        if not doc_data:

            print("--------")
            logging.warning(f"{instance_id} is not founded in Instance table")
            raise HTTPException(status_code=404, detail="Document id is not valid")
        
        for data in doc_data:

            print(f" ID: {data.id} \nname: {data.name} \nstatus: {data.status}")
            db.delete(data)

        db.commit()

        logging.info(f"ID: {instance_id}'s documents deleted from Documents table")

        print(f"{instance_id}'s documents deleted from Document table")

        instance_data = db.query(Instance).filter(Instance.id == instance_id).first()

        if not instance_data:
            logging.warning(f"{instance_id} is not founded in Instance table")
            raise HTTPException(status_code=404, detail="Instance id is not valid")
        
        print("Instance data: ", instance_data)
            
        collection_name = instance_data.name

        print("Collection name: ", collection_name)

        db.delete(instance_data)

        db.commit()

        logging.info(f"ID: {instance_id}'s details deleted from Instance table")

        print(f"{instance_id}'s details deleted from Instance table")

        result = delete_collection(collection_name, embedding)

        logging.info(f"Collection: {collection_name} deleted from vector store")

        print(f"Collection: {collection_name} deleted from vectore store")

        return f"{instance_id} deleted"

    except Exception as e:
        logging.error("Error in deletation")

        print(f"Error {e} occured during deletation of {instance_id}")

        return "Error during instance deletation"