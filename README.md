# AI Dungeon Master - Agent Skills for Claude Code

This directory contains three specialized agent skills designed to work together to build the AI Dungeon Master application for Pathfinder 1e.

## Overview

These skills transform Claude Code into a team of expert developers, each with specialized knowledge and responsibilities:

1. **Full-Stack Developer Agent** - Builds the complete web application (backend + frontend)
2. **AI Engineer Agent** - Handles AI integration, voice processing, and token management
3. **Pathfinder Rules Consultant Agent** - Ensures game mechanics are implemented correctly

## Quick Start

### Option 1: Manual Installation (Recommended)

1. **Upload Skills to Claude Code:**
   - Open Claude Code (via CLI: `claude code` or desktop app)
   - Navigate to Skills settings
   - Click "Add Skill" for each of the three agent files
   - Or copy the `.md` files to your skills directory

2. **Start Development:**
   ```
   "I need to build the AI Dungeon Master application. 
   Read the full specification at /path/to/AI_DM_Project_Specification.md 
   and let's start with Phase 1: MVP"
   ```

3. **Claude Will Automatically:**
   - Load the appropriate agent skill based on your question
   - Full-Stack Dev Agent: For API routes, database models, React components
   - AI Engineer Agent: For GPT-4o-mini integration, voice processing
   - Rules Consultant: For combat mechanics, character creation validation

### Option 2: Project-Based Approach

Create a dedicated Claude Project for this development:

1. **Create New Project** in Claude (claude.ai or app)
2. **Upload Custom Instructions:**
   - Add the specification document
   - Add all three agent skill files
3. **Set Project Context:**
   ```
   You are building an AI-powered Dungeon Master for Pathfinder 1e.
   
   You have three specialized roles:
   - Full-Stack Developer (backend/frontend)
   - AI Engineer (LLM/voice integration)
   - Rules Consultant (Pathfinder mechanics)
   
   Switch between roles based on the question asked.
   ```

## How the Agents Work Together

### Example Workflow

**You:** "I need to implement character creation"

**Claude:** *Activates Rules Consultant Agent*
"Let me explain the Pathfinder 1e character creation rules..." 
[Provides point-buy system, racial traits, class features]

**You:** "Now implement this as a database model and API"

**Claude:** *Switches to Full-Stack Developer Agent*
"Here's the SQLAlchemy model and FastAPI routes..."
[Creates character.py model, character routes, validation schemas]

**You:** "Add Quick Start character generation using AI"

**Claude:** *Switches to AI Engineer Agent*
"I'll create an AI prompt that generates optimized character builds..."
[Implements GPT-4o-mini integration for character generation]

### Agent Responsibilities

#### Full-Stack Developer Agent
**Triggers:**
- "Create an API endpoint for..."
- "Build a React component for..."
- "Set up the database schema"
- "Implement WebSocket for..."
- "How should I structure the project?"

**Provides:**
- Complete code implementations
- Architecture decisions
- Best practices
- Deployment guidance
- Testing strategies

#### AI Engineer Agent
**Triggers:**
- "How do I integrate GPT-4o-mini?"
- "Implement speech-to-text"
- "Add voice narration"
- "Optimize token usage"
- "The AI DM isn't responding correctly"

**Provides:**
- Prompt engineering templates
- Voice processing code
- Token budget management
- AI behavior tuning
- Audio processing pipelines

#### Pathfinder Rules Consultant
**Triggers:**
- "How does [game mechanic] work?"
- "Is this character build valid?"
- "Calculate attack roll for..."
- "What's the DC for..."
- "How should resurrection work?"

**Provides:**
- Game mechanics explanations
- Calculation formulas
- Rule interpretations
- Balance validation
- Edge case resolutions

## Usage Examples

### Example 1: Building the Backend

```
You: Let's start building the backend. Create the project structure 
and database models.

Claude: [Activates Full-Stack Developer Agent]

I'll set up the FastAPI backend with SQLAlchemy models. First, 
let's create the project structure...

[Provides complete backend setup with:
- main.py
- database.py
- models/player.py
- models/character.py
- schemas/
- routers/
]
```

### Example 2: Implementing Combat

```
You: I need to implement combat mechanics. How does initiative work?

Claude: [Activates Rules Consultant Agent]

Initiative in Pathfinder 1e works like this:
- Each combatant rolls d20 + DEX modifier
- Order is highest to lowest
- Ties go to higher DEX modifier

Here's the calculation formula...

You: Now implement this in code.

Claude: [Switches to Full-Stack Developer Agent]

Here's the combat manager implementation...

[Provides Python code for initiative tracking, turn management]
```

### Example 3: Voice Integration

```
You: Add voice narration for the AI DM responses.

Claude: [Activates AI Engineer Agent]

I'll implement TTS using Chatterbox Turbo. Here's the voice 
service...

[Provides:
- TTS service implementation
- Voice sample management
- Audio streaming to clients
- Frontend audio playback component
]
```

## Tips for Effective Collaboration

### 1. Start with the Specification
Always reference the main specification document:
```
"Read the specification at [path] and let's implement Phase 1"
```

### 2. Be Clear About What You Need
Good prompts:
- "Implement the Character model with all Pathfinder stats"
- "Create a WebSocket handler for real-time gameplay"
- "Explain how spell slots work and implement the calculation"

Vague prompts (less effective):
- "Make the game work"
- "Add characters"
- "Do the combat thing"

### 3. Ask for Validation
```
"Rules Consultant: Is this character build valid?"
"AI Engineer: Is this prompt efficient for token usage?"
"Full-Stack Dev: Review this API design for scalability"
```

### 4. Request Cross-Agent Collaboration
```
"I need to implement dice rolling. Rules Consultant: explain 
the mechanics. Full-Stack Dev: implement it in the backend. 
Then add visual dice animation in React."
```

### 5. Iterate Based on Testing
```
"I tested the combat system and initiative isn't sorting correctly. 
Full-Stack Dev: debug the sorting logic."

"The AI DM is being too verbose. AI Engineer: optimize the prompt 
to keep responses under 500 tokens."
```

## File Structure

```
ai-dm-agent-skills/
├── README.md (this file)
├── fullstack-developer-agent.md
├── ai-engineer-agent.md
└── pathfinder-rules-consultant.md
```

## Integration Checklist

- [ ] All three agent skills uploaded to Claude Code
- [ ] Main specification document accessible
- [ ] Development environment set up (Python, Node.js)
- [ ] Database (PostgreSQL/SQLite) ready
- [ ] OpenAI API key obtained
- [ ] Claude Code has access to project directory

## Common Issues & Solutions

### Issue: Claude doesn't switch agents automatically
**Solution:** Explicitly name the agent:
```
"Full-Stack Dev: create this API route"
"Rules Consultant: validate this character"
```

### Issue: Responses are too generic
**Solution:** Provide more context:
```
"We're at Phase 2 of development. The database and basic API 
are done. Now I need voice integration. AI Engineer: implement 
Whisper STT."
```

### Issue: Conflicting advice between agents
**Solution:** Ask for reconciliation:
```
"The Rules Consultant says initiative ties go to higher DEX, 
but the Full-Stack Dev's code breaks ties randomly. Which is 
correct and update the code."
```

## Development Phases (from Specification)

### Phase 1: MVP (4-6 weeks)
- Player registration
- Basic character creation (Quick Start)
- Campaign creation with 4-letter codes
- Text-based gameplay
- Basic dice rolling
- Simple reference library
- AI DM narration (text only)
- Token budget tracking

**Primary Agent:** Full-Stack Developer

### Phase 2: Enhanced Features (4-6 weeks)
- Voice input (Whisper STT)
- Voice output (TTS narration)
- Full character creation wizard
- Turn management system
- Combat tracker
- Advanced dice system

**Primary Agents:** AI Engineer + Full-Stack Developer

### Phase 3: Polish (3-4 weeks)
- Offline mode
- Character leveling
- Inventory management
- Death & resurrection
- Session statistics

**Primary Agent:** Full-Stack Developer
**Consultant:** Rules Consultant

### Phase 4: Advanced (4-6 weeks)
- Voice cloning
- AI character portraits
- Map visualization
- Tutorial system

**Primary Agent:** AI Engineer

## Support & Feedback

If you encounter issues or need clarification:

1. **For Code Issues:** Ask the Full-Stack Developer Agent
2. **For AI Behavior:** Ask the AI Engineer Agent
3. **For Game Rules:** Ask the Rules Consultant Agent
4. **For Architecture Decisions:** Ask Full-Stack Developer
5. **For Token Optimization:** Ask AI Engineer
6. **For Balance Questions:** Ask Rules Consultant

## Next Steps

1. Read the main specification: `AI_DM_Project_Specification.md`
2. Set up your development environment
3. Start with: "Let's begin Phase 1 implementation. Full-Stack Dev: create the project structure and database models."
4. Follow the implementation phases in order
5. Test frequently with real game scenarios

## License

These agent skills are part of the AI Dungeon Master project and are free to use and modify for your own projects.

---

**Happy Building!** 🎲🐉🎮
