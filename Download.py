from datasets import load_dataset

# Stream modern, clean English web text without downloading the full dataset
dataset = load_dataset("HuggingFaceFW/fineweb", name="sample-10BT", split="train", streaming=True)

target_bytes = 300 * 1024 * 1024  # 300 MB
written_bytes = 0

with open("corpus_300mb.txt", "w", encoding="utf-8") as f:
    for row in dataset:
        line = row["text"].strip() + "\n\n"
        encoded = line.encode("utf-8")
        if written_bytes + len(encoded) > target_bytes:
            break
        f.write(line)
        written_bytes += len(encoded)

print(f"Saved {written_bytes / (1024 * 1024):.2f} MB to corpus_300mb.txt")