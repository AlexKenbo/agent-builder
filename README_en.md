# AI Agent Builder

[Русский](README.md) · [Terms of use](#terms-of-use)

**Build an AI agent you can trust with your work.**

AI Agent Builder is an AI agent that helps you create and improve other agents. It works in Claude Code, Codex, and OpenCode. Describe what you need in your own words, design the agent together, and test it on real tasks.

Much of what you know as a professional is hard to fit into a prompt. Which details matter in a particular situation? When should you make an exception to your usual process? How do you spot an answer that sounds convincing but gets something important wrong?

The builder helps you work through these questions and turn your expertise into instructions your agent can follow.

## From a personal AI assistant to an autonomous AI agent

You decide how much the agent can do on its own.

- **An AI assistant** works alongside you. It helps you analyze information, make decisions, draft documents, and handle individual tasks.
- **An autonomous AI agent** plans and carries out the work, uses the tools available to it, checks the result, and consults you in the situations you agree on.

One agent can work in both modes. You can give it more responsibility as you gain confidence in its work.

## Who it’s for

- **Professionals** who want an AI assistant that knows their methods and quality standards.
- **Business owners and team leads** who want to build AI agents that draw on their team’s expertise.
- **AI agent developers** who want a systematic way to design, test, and improve agent capabilities.

## How the builder helps

- Identify which parts of your work to delegate to AI.
- Explore how you work using documents, messages, past projects, and previous AI conversations you choose to share.
- Turn your domain knowledge, decision-making process, and quality standards into instructions.
- Set up a working agent in your preferred environment.
- Test the agent on new tasks to find out what it can handle on its own and where it still needs your input.

**An idea is enough to get started.** You can bring instructions, a knowledge base, or examples of past work if you have them. You can also bring an existing agent and work with the builder to improve it.

## How to build your own AI agent

You’ll need Claude Code, Codex, or OpenCode with access to a language model. The builder requires no separate installation.

### 1. Download the builder

[Download the ZIP file](https://github.com/AlexKenbo/agent-builder/archive/refs/heads/main.zip) and extract it to a folder of your choice.

Or clone the repository with Git.

```bash
git clone https://github.com/AlexKenbo/agent-builder.git
cd agent-builder
```

### 2. Open the project

Open the builder’s folder as a project in your chosen tool and start a new conversation. The project instructions are in Russian. You can ask the builder to work with you in English.

If you use a terminal, run the command for your tool from the project folder.

| Tool | Command |
|---|---|
| Claude Code | `claude` |
| Codex | `codex` |
| OpenCode | `opencode` |

### 3. Describe the agent you want

Start with what you already know. You don’t need a special prompt.

**If you have an idea but haven’t picked a task yet**

> I lead a sales team and want to build an AI assistant. Help me figure out which tasks I could delegate to it.

**If you already have a task in mind**

> I want to build an AI agent that analyzes customer interviews, identifies recurring problems, and makes recommendations for the product team.

**If you want the agent to use your own methods**

> I’m a designer. I’d like an assistant that reviews user interfaces the way I do. I have meeting notes, messages, and examples of past reviews. Let’s go through them together.

**If you already have an agent**

> I have an AI agent that drafts sales proposals. It handles routine requests well but often makes mistakes in unusual cases. Help me find out why and improve it.

### 4. Work with the builder to refine your agent

The builder suggests a starting point, asks follow-up questions, and helps you turn your idea into a working agent.

You can discuss each decision, review the work at agreed milestones, or let the builder handle development independently.

Each agent has its own folder under `harnesses/`. You can return to it in a later session and pick up where you left off.

## How the AI agent builder works

![How to share your expertise with an AI agent and find out which tasks it can handle.](docs/slides/en/01-overview.png)

![You describe the help you need. The builder asks questions and turns your answers into instructions the agent can follow in a new conversation.](docs/slides/en/02-dialogue.png)

![You can build a first version in a few hours. Discuss the task, review a draft, and try the agent at work. Bring your feedback to the builder to refine the agent.](docs/slides/en/03-first-version.png)

![Task 1 uses capabilities A and B. Task 2 uses B and C. Both tasks draw on the same capability B.](docs/slides/en/04-tasks-and-capabilities.png)

![Each capability combines domain knowledge, reasoning, practical skills, and criteria for judging the quality of the result.](docs/slides/en/05-expertise.png)

![You can build a skill for an existing agent, a personal AI assistant, or a team of agents.](docs/slides/en/06-agent-types.png)

![The builder helps you choose tasks, gather materials, understand your field, develop capabilities, set up the agent, and evaluate its work.](docs/slides/en/07-builder-capabilities.png)

## Sources and methodology

I drew on [research into how experts solve problems](https://www.cmu.edu/teaching/resources/Research/cognitive/Chi1981.pdf) and my own experience building AI agents. I studied how [Meta](https://engineering.fb.com/2026/09/02/ml-applications/organizational-second-brain-ai-learns-from-experts/) and [Spotify](https://engineering.atspotify.com/2026/6/encoding-your-domain-expert-the-context-layer-behind-spotifys-data-assistant) pass specialist knowledge on to agents and how [Anthropic](https://claude.dev/blog/unhobbling-agent-harnesses/) designs agent harnesses, the instructions, tools, and checks that guide an agent’s work. In [a worked example about a business analyst](subject/expertise.md#intent), I show how to [identify the capability an agent needs](subject/expertise.md#units) and decide what counts as a good result. Both sections of the example are in Russian.

## Terms of use

**Individuals can use the builder for free.** You can independently create an assistant for your work, regardless of your employer’s size, or build agents for paying clients.

Companies need **a paid license** to deploy the builder itself only if they have **70 or more employees** or **at least US$10 million in annual revenue**.

**Agents, skills and agent outputs** can be freely used, modified and sold by anyone, including large companies.

[Read the full Agent Builder Community License 1.0](LICENSE.md#english)
