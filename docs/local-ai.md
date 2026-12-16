# Local AI

The bridge does not care where the AI model runs. With a model on your own computer, or on another one in your network, **what the agent reads from your designs stays with you**,
and it costs nothing per request. (Shapr3D itself still syncs your projects to its own cloud, that has nothing to do with the bridge.)

You need three things:

1. a model that can call tools,
2. a program that serves it with an OpenAI-compatible address, such as [llama.cpp](https://github.com/ggml-org/llama.cpp), LM Studio or Ollama,
3. a local agent that speaks MCP. This page uses [OpenCode](https://opencode.ai).

## Set it up

Install the bridge first, see [Install](install.md). Then add it to OpenCode:

```sh
shapr3d-bridge add opencode
```

Tell OpenCode where your model is, in `~/.config/opencode/opencode.json`. Keep what is already there, and put in your address and the name of your model:

```json
{
  "model": "local/my-model",
  "providers": {
    "local": {
      "name": "My local model",
      "package": "@opencode/ai/providers/openai-compatible",
      "settings": { "baseURL": "http://127.0.0.1:8080/v1", "timeout": false },
      "models": {
        "my-model": {
          "name": "My model",
          "limit": { "context": 65536, "output": 8192 },
          "capabilities": { "tools": true, "input": ["text"], "output": ["text"] }
        }
      }
    }
  }
}
```

Copy the folder [`skills/shapr3d`](../skills/shapr3d) to `~/.config/opencode/skills/`. Small models need these instructions more than large ones do.

Restart OpenCode (`opencode service restart`) and ask: *"What is open in Shapr3D?"*

## What to expect

Our own test: OpenCode 2.5 with Qwen4 35B-A3B (Q5) in llama.cpp on an RTX 5090, one try each, all results checked by calculation.

| Task | Time | Result |
|---|---|---|
| Read the open project and answer four questions | 67 s | all correct |
| Make the box 10 mm taller and keep the history | 67 s | exact |
| Add a hole to a part | 84 s | exact |
| Model a new plate with holes and open it | 162 s | exact |
| Drill four holes into the right one of two bodies | 271 s | exact |

Smaller models and slower graphics cards have not been tested. [Tell us](https://github.com/CzechPrint3D/shapr3d-bridge/issues) how it went with yours.

## Good to know

- The bridge and the agent run on the Mac with Shapr3D. The model can run on another computer.
- Give one task at a time, with exact dimensions and the name of the step or body.
- Look at the measured numbers. A local model makes more mistakes than a large one.
- Check that your agent has no online model or online tool set up if nothing may leave your network.
