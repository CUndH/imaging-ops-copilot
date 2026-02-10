from packages.agent.cli import build_indexes

if __name__ == "__main__":
    build_indexes("data/kb", "data/chroma")
    print("KB indexed into data/chroma")
