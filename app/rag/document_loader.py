
import re

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import PROJECT_ROOT


SOP_PATH = (
    PROJECT_ROOT
    / "data"
    / "policy"
    / "Cold_Chain_Incident_SOP_v2.md"
)


def load_sop_document() -> Document:
    """Load the cold-chain SOP from the policy directory."""

    if not SOP_PATH.exists():
        raise FileNotFoundError(
            f"SOP document not found: {SOP_PATH}"
        )

    content = SOP_PATH.read_text(encoding="utf-8").strip()

    if not content:
        raise ValueError("The SOP document is empty.")

    return Document(
        page_content=content,
        metadata={
            "source": SOP_PATH.name,
            "document_type": "standard_operating_procedure",
            "version": "2.4",
            "effective_date": "2021-01",
            "department": "Southern California Logistics Operations",
        },
    )


def split_sop_document(
    document: Document,
) -> list[Document]:
    """Split the SOP by numbered operational sections."""

    section_pattern = re.compile(
        r"(?m)^### (\d+)\. (.+)$"
    )

    matches = list(
        section_pattern.finditer(document.page_content)
    )

    if not matches:
        raise ValueError(
            "No numbered SOP sections were found."
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=700,
        chunk_overlap=100,
        separators=[
            "\n\n",
            "\n",
            ". ",
            " ",
        ],
        add_start_index=True,
    )

    chunks = []

    for index, match in enumerate(matches):
        section_number = int(match.group(1))
        section_title = match.group(2).strip()

        start = match.start()

        if index + 1 < len(matches):
            end = matches[index + 1].start()
        else:
            end = len(document.page_content)

        section_text = document.page_content[start:end].strip()

        section_document = Document(
            page_content=section_text,
            metadata={
                **document.metadata,
                "section_number": section_number,
                "section_title": section_title,
                "start_index": start,
            },
        )

        if len(section_text) <= 700:
            section_chunks = [section_document]
        else:
            section_chunks = splitter.split_documents(
                [section_document]
            )

            for chunk in section_chunks:
                chunk.metadata["start_index"] += start

        for chunk in section_chunks:
            chunk.metadata["chunk_id"] = (
                f"SOP-{section_number:03d}"
            )
            chunks.append(chunk)

    return chunks
