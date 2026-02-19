from fastapi import HTTPException
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader
from langchain_chroma import Chroma
import logging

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


def files_validation(file, file_name):

    try:

        logging.info(f"File validation of {file_name} is started...")

        if not file.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=404, detail="Upload PDFs files.")
        
        print("Validated file: ", file, "\n\n")

        logging.info(f"{file_name} is validate and it's in correct format")

        return file
    
    except Exception as e:
        logging.warning("Error during file validation")

        print("Error during file validation")

        return "Error during file validation"
    

def extract_text(pdf_filepath, file_name):

    try:

        logging.info(f"Text extraction of {file_name} is started...")

        print("Text extraction file: ", pdf_filepath, "\n\n")

        loader = PyPDFLoader(pdf_filepath, mode="single")

        docs = loader.load()

        print("Docs: ", docs, "\n\n")
        print("Length of docs: ", len(docs), "\n\n")

        docs = docs[0].page_content

        print("Docs content: ", docs, "\n\n")

        logging.info(f"Text extraction of {file_name} is done")

        return docs
    
    except Exception as e:
        logging.warning(f"Error occured during text extraction. Error:{e}")

        print(f"Error {e} occured during text extraction from pdf")

        return "Error in text extraction"

def chunk_text(docs, file_name):

    try:

        logging.info(f"Chunking of {file_name}'s text is started...")
        
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=100)
        
        chunks = text_splitter.split_text(docs)

        print("Chunked text: ", chunks, "\n\n")

        print("Length of chunks: ", len(chunks), "\n\n")

        file = 'chunks.txt'

        with open(file, 'a', encoding='utf-8') as f:
            for chunk in chunks:
                f.write(chunk)

        logging.info(f"Chunking of {file_name} is done")

        return chunks
    
    except Exception as e:
        logging.warning("Error during chunking the text")

        print(f"Error {e} occurd during chunking the text")

        return "Error in chunking text"

def vectores_store(collection_name, chunks, embedding, file_name):

    try:

        logging.info(f"Vectore storng of {collection_name} is started...")

        vectore_store = Chroma(collection_name=collection_name, embedding_function=embedding, persist_directory="./chroma")

        metadatas = [{"source": file_name} for _ in chunks]

        document_ids = vectore_store.add_texts(texts=chunks,metadatas=metadatas)

        print("Embedding: ", embedding, "\n\n")
        
        print("document id from vectore store: ", document_ids, "\n\n")

        logging.info(f"{collection_name} collection successfully stored in vectore database")

        return vectore_store
    
    except Exception as e:
        logging.warning("Error during storing documents in vector store")

        print(f"Error: {e} occured during vectore store")

        return "Error durig vector store"
    

def query_vectore_store(query, collection_name, embedding):

    try:

        vectore_store = Chroma(collection_name=collection_name, embedding_function=embedding, persist_directory="./chroma")

        retriver = vectore_store.as_retriever(search_type="mmr",search_kwargs={"k":14})

        print("retriver: ", retriver, "\n\n")
        
        retriver = retriver.invoke(query)

        print("Retriver: ", retriver, "\n\n")

        print("Task completed")

        logging.info("Based on query retrival successfully done")

        return retriver
    
    except Exception as e:
        logging.warning("Error in retriving documents")

        print(f"An Error occured during retriving text, Error:{e}")

        return "Error in retriving documents"

def delete_collection(collection_name, embedding):

    try:
        
        vectores_store = Chroma(collection_name=collection_name, embedding_function=embedding, persist_directory="./chroma")

        vectores_store._client.delete_collection(vectores_store._collection.name)

        print(f"Collection: {collection_name} deleted from vectore store")

        return "Collection deleted from vectore store"

    except Exception as e:
        logging.error(f"An error occured during vectore store deletation. Error: {e}")

        print(f"Error {e} during collection deletation")

        return "Error during collection deletation"