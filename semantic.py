"""BGE Chinese encoder, local files only."""
import os
from functools import lru_cache
import torch
from transformers import AutoModel, AutoTokenizer


@lru_cache(maxsize=1)
def load():
    path = os.environ["BGE_DIR"]
    return (AutoTokenizer.from_pretrained(path, local_files_only=True),
            AutoModel.from_pretrained(path, local_files_only=True, use_safetensors=True).eval())


@torch.inference_mode()
def encode(text, query=False):
    tokenizer, model = load()
    if query:
        text = "为这个句子生成表示以用于检索相关文章：" + text
    batch = tokenizer(text, truncation=True, max_length=512, return_tensors="pt")
    cls = model(**batch).last_hidden_state[:, 0]
    return torch.nn.functional.normalize(cls, dim=1)[0].tolist()
