# Desearch Web Search for Ollama

Ask a question from your terminal. A local Ollama model chooses a search query, the CLI runs one Desearch Web Search request, and Ollama answers using the returned snippets. The CLI prints up to five source URLs from Desearch below the answer.

## Setup

Install [Python 3.12](https://www.python.org/downloads/) and [Ollama](https://ollama.com/download). The example was tested with Ollama 0.13.5 and `qwen3:4b`, a model with tool calling.

From the repository root, run these commands in a Bash or Zsh terminal.

```sh
cd ollama-web-search
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --requirement requirements.txt
python -m unittest discover -v
```

If Ollama is stopped, run `ollama serve` in another terminal. The CLI connects to the default local address, `127.0.0.1:11434`. Download the example model.

```sh
ollama pull qwen3:4b
```

## Search

Get an API key from [Desearch Console](https://console.desearch.ai) and export it as `DESEARCH_API_KEY` in your active terminal. Keep the key in your environment. The CLI sends it only in the Desearch authorization header.

```sh
python ollama_web_search.py "Using web search, what does Python's pathlib module do? Answer in one sentence."
```

Use `--model` to select another locally installed model that supports tool calling. Each invocation makes at most one [Desearch SERP Web Search request](https://www.desearch.ai/docs/api-reference/get-web). It sends the generated search query to Desearch and passes the selected result titles, snippets and URLs to local Ollama. Searches that return results use your Desearch balance. See [pricing and billing](https://www.desearch.ai/docs/guide/introduction/pricing-and-billing) for details.

If the model returns no tool call, try the example model and question. If Desearch finds no usable matches, the CLI reports that outcome. Check Ollama is running locally if the CLI cannot connect. Check the API key in Desearch Console if the CLI reports an authorization error.

Press Ctrl-C to stop an in-progress invocation. To remove the example environment, deactivate it and delete the `.venv` directory. Report bugs in the repository's [issues](https://github.com/Desearch-ai/desearch-py-examples/issues).
