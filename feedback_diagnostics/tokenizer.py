"""Exact plain Qwen2.5 chat serialization for offline preparation, no model load."""
from auxiliary_sft.build import load_tokenizer
from functools import lru_cache
import re


class Tokenizer:
    def __init__(self,path):
        self.native=load_tokenizer(path).native
        added=self.native.get_added_tokens_decoder()
        self.fast=(self.native.normalizer is None or str(self.native.normalizer)=='NFC()') and all(not t.lstrip and not t.rstrip and not t.single_word and t.content.isascii() for t in added.values())
        contents=sorted((t.content for t in added.values()),key=len,reverse=True)
        self.special=re.compile('('+'|'.join(re.escape(x) for x in contents)+')')
        self.special_set=set(contents)
        self.pieces=lru_cache(maxsize=100000)(lambda piece:len(self.native.model.tokenize(piece)))
        self.lines=lru_cache(maxsize=20000)(lambda line:len(self.native.encode(line,add_special_tokens=False).ids))
        self.checked=0

    def count_text(self,text):
        if not self.fast:return len(self.encode(text))
        total=0
        for chunk in self.special.split(text):
            if chunk in self.special_set:total+=1
            elif chunk:
                if self.native.normalizer is not None:chunk=self.native.normalizer.normalize_str(chunk)
                if '\r' in chunk or any(c in chunk for c in ('\v','\f','\x85','\u2028','\u2029')):
                    total+=sum(self.pieces(piece) for piece,_ in self.native.pre_tokenizer.pre_tokenize_str(chunk))
                else:
                    # Qwen's pretokenizer cannot cross a nonblank newline except
                    # through blank whitespace lines; keep those runs together.
                    lines=[]
                    for line in chunk.splitlines(keepends=True):
                        if not line.strip() and lines:lines[-1]+=line
                        else:lines.append(line)
                    total+=sum(self.lines(line) for line in lines)
        if self.checked<8:
            actual=len(self.encode(text));self.checked+=1
            if actual!=total:raise ValueError(f'Cached Qwen token count differs: {total} versus {actual}')
        return total

    def count_messages(self,messages):
        return self.count_text(self.apply_chat_template(messages,tokenize=False))
    def encode(self,text,add_special_tokens=False):return self.native.encode(text,add_special_tokens=add_special_tokens).ids
    def decode(self,ids):return self.native.decode(ids,skip_special_tokens=False)
    def apply_chat_template(self,messages,tokenize=True,add_generation_prompt=True):
        if any(m['role'] not in ('system','user','assistant') for m in messages):
            raise ValueError('Only plain Qwen2.5 messages are supported')
        text=''.join('<|im_start|>'+m['role']+'\n'+m['content']+'<|im_end|>\n' for m in messages)
        if add_generation_prompt:text+='<|im_start|>assistant\n'
        return self.encode(text) if tokenize else text
