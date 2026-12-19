#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
synonym_lexicon.py —— 公开常识同义词词典（单一数据源）+ 确定性 train/heldout 切分

宪法 v4.5：全部为公开常识英文词，本机自举构造，零外部模型/付费 SDK/积分，
素材与词典留本机零外传。

设计（创始人指令3：把同义词正样本对加进训练、留一部分出来测真迁移）：
  · GENRE_SYNONYMS 全量词典：题材名 -> 该题材的公开常识同义词（词表内为主）。
  · SYN_TRAIN：进词向量共现注入 + crossmodal 对齐正对（"加进训练集"）。
  · SYN_HELD ：从上述两处完全排除，从未训练，用于诚实评测"词典外迁移词"。
  · 切分确定性（按字母序固定比例），可复现，避免随机性污染泛化结论。

被 crossmodal_understanding.py / semantic_word2vec.py / retrieval_eval.py 共同引用，
确保训练与评测口径一致、无重复定义。
"""
import random

# 全量同义词词典：只收公开常识词；词表内词优先（OOV 词无法进词向量共现，训练无意义）。
GENRE_SYNONYMS = {
    "cat": ["kitten", "kitty", "tabby"],
    "dog": ["puppy", "canine", "bark"],
    "flower": ["bloom", "blossom", "petal", "flora", "blooms"],
    "mountain": ["peak", "hill", "ridge", "summit", "mount"],
    "ocean": ["sea", "wave", "coast", "marine", "tide"],
    "food": ["meal", "dish", "cooking", "recipe", "dining"],
    "forest": ["trees"],
    "car": ["vehicle", "motor", "driving", "auto", "automotive"],
    "brain": ["mind", "cortex", "neuron"],
    "cathedral": ["church", "temple"],
    "snow": ["snowflake", "winter", "frost"],
    "insect": ["bug", "beetle"],
    "waterfall": ["cascade", "falls", "cataract"],
    "castle": ["fortress"],
    "bridge": ["overpass", "span"],
    "ship": ["vessel", "boat", "cruise"],
    "airplane": ["aircraft", "plane", "aviation", "jet", "flying", "airline"],
    "fish": ["aquatic", "fin", "marine"],
    "city": ["town", "urban", "skyline"],
    "moon": ["lunar", "satellite", "moonlight"],
    "sunset": ["twilight", "evening"],
}

SPLIT_SEED = 20261220
TRAIN_RATIO = 0.7


def split_synonyms(ratio=TRAIN_RATIO):
    """确定性切分：每题材按字母序，前 ratio 进 train，其余进 held。
    单题材词数<2 无法留出时全部进 train（不产生 held）。"""
    train, held = {}, {}
    for g in sorted(GENRE_SYNONYMS):
        words = sorted(GENRE_SYNONYMS[g])
        if len(words) < 2:
            train[g] = words[:]
            continue
        n_train = max(1, min(len(words) - 1, round(len(words) * ratio)))
        train[g] = words[:n_train]
        held[g] = words[n_train:]
    return train, held


SYN_TRAIN, SYN_HELD = split_synonyms()

# 形态变体：用于评测"词形还原"策略（词根在 train，变体作为未见查询）。
# 词根 -> 变体（变体多为复数/派生，部分在词表、部分 OOV，由策略层处理）。
MORPH_VARIANTS = {
    "bloom": ["blooms"],
    "blossom": ["blossoms"],
    "kitten": ["kittens"],
    "puppy": ["puppies"],
    "planet": ["planets"],
    "flower": ["flowers"],
    "mountain": ["mountains"],
}


if __name__ == "__main__":
    nt = sum(len(v) for v in SYN_TRAIN.values())
    nh = sum(len(v) for v in SYN_HELD.values())
    print(f"全量 {sum(len(v) for v in GENRE_SYNONYMS.values())} 词 / "
          f"train {nt} 词 / held {nh} 词 / {len(SYN_TRAIN)} 题材")
    print("HELD（从未训练，诚实迁移评测）:")
    for g, ws in SYN_HELD.items():
        print(f"  {g:10s}: {ws}")
