"""
Backend Code Generation Agent
Generates Node.js/FastAPI backend code using Gemini 2.5 Pro.
"""

from typing import Dict, Any
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, SystemMessage
from config import CONFIG, FRAMEWORK_CONFIG
import logging
import json
import re
import traceback

logger = logging.getLogger(__name__)


class BackendGenerator:
    """Agent that generates backend code using Gemini 2.5 Pro"""
    
    def __init__(self):
        """Initialize the backend generator with Gemini 2.5 Pro"""
        model_config = FRAMEWORK_CONFIG.model_configs["code"]
        self.llm = ChatGoogleGenerativeAI(
            model=model_config["model"],
            temperature=model_config["temperature"],
            max_tokens=model_config["max_tokens"],
            google_api_key=CONFIG.google_api_key,
            top_p=model_config.get("top_p", 0.9),
        )
        logger.info(f"Backend Generator initialized with {model_config['model']} (Gemini 2.5 Pro)")
    
    def _extract_json(self, content: str) -> str:
        """Extract and clean JSON from response with robust error handling"""
        if not content:
            return "{}"
        
        # Step 1: Remove markdown code fences
        try:
            if "```json" in content:
                parts = content.split("```json", 1)
                if len(parts) > 1:
                    end_parts = parts[1].split("```", 1)
                    content = end_parts[0].strip()
            elif "```" in content:
                parts = content.split("```", 1)
                if len(parts) > 1:
                    end_parts = parts[1].split("```", 1)
                    content = end_parts[0].strip()
        except Exception:
            pass
        
        content = content.strip()
        
        # Step 2: Fix escape sequences and control characters
        try:
            # Replace literal newlines, carriage returns, and tabs inside strings
            def fix_string_content(match):
                string_content = match.group(0)
                string_content = string_content.replace('\n', '\\n')
                string_content = string_content.replace('\r', '\\r')
                string_content = string_content.replace('\t', '\\t')
                return string_content
            
            # Find all quoted strings and fix control characters
            content = re.sub(r'"(?:[^"\\]|\\.)*"', fix_string_content, content, flags=re.DOTALL)
            
            # Fix invalid escape sequences
            content = re.sub(r'\\(?!["\\/bfnrtu])', r'\\\\', content)
            
        except Exception as e:
            logger.debug(f"Error fixing JSON: {e}")
            content = content.replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')
        
        # Step 3: Validate or find JSON object
        try:
            json.loads(content)
            return content
        except json.JSONDecodeError:
            logger.debug("Direct JSON parsing failed, attempting regex extraction")
            json_pattern = r'\{(?:[^{}]|(?:\{[^{}]*\}))*\}'
            matches = re.findall(json_pattern, content, re.DOTALL)
            if matches:
                for match in sorted(matches, key=len, reverse=True):
                    try:
                        json.loads(match)
                        logger.debug("Successfully extracted JSON with regex")
                        return match
                    except json.JSONDecodeError:
                        continue
        
        logger.debug("Could not extract valid JSON, returning cleaned content")
        return content
    
    def generate_code(
        self,
        requirements: Dict[str, Any],
        tech_stack: Dict[str, Any],
        architecture: Dict[str, Any],
    ) -> Dict[str, str]:
        """Generate backend code based on requirements using Gemini 2.5 Pro"""
        
        # Add None checks
        if tech_stack is None:
            tech_stack = {}
        if requirements is None:
            requirements = {}
        if architecture is None:
            architecture = {}
        
        backend_tech = tech_stack.get("backend", {})
        # Ensure backend_tech is a dict
        if not isinstance(backend_tech, dict):
            backend_tech = {"framework": str(backend_tech) if backend_tech else "nodejs-express"}
        
        framework = backend_tech.get("framework", "nodejs-express")
        
        database_tech = tech_stack.get("database", {})
        if not isinstance(database_tech, dict):
            database_tech = {"primary": str(database_tech) if database_tech else "mongodb"}
        
        database = database_tech.get("primary", "mongodb")
        
        # Extract features safely
        features = requirements.get("features", [])
        if isinstance(features, list):
            feature_names = []
            for f in features[:3]:
                if isinstance(f, dict):
                    feature_names.append(f.get("name", str(f)))
                else:
                    feature_names.append(str(f))
            features_str = ", ".join(feature_names)
        else:
            features_str = "basic features"
        
        system_prompt = f"""You are an expert {framework} backend developer.

Generate backend code as a JSON object where:
- Keys are file paths (e.g., "backend/package.json")
- Values are file contents as strings

Use simple, clean code. Focus on structure over complexity.

Return ONLY the JSON object."""
        
        user_prompt = f"""Create a {framework} backend with:
- package.json with dependencies
- src/server.js (main entry)
- src/routes/api.js (API routes)
- src/models/Model.js ({database} model)
- src/middleware/auth.js (JWT auth)
- .env.example

Project: {requirements.get('project_name', 'backend')}
Database: {database}
Features: {features_str}

Return simple, valid JSON."""
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
        
        try:
            response = self.llm.invoke(messages)
            content = getattr(response, "content", None)
            if content is None:
                content = str(response)
            content = content or "{}"
            
            # Extract and clean JSON
            content = self._extract_json(content)
            
            try:
                code_files = json.loads(content)
                if isinstance(code_files, dict) and code_files:
                    logger.info(f"Gemini 2.5 Pro generated {len(code_files)} backend files")
                    return code_files
                logger.warning("Backend response is not a valid dictionary, returning empty")
                return {}
            except json.JSONDecodeError as e:
                logger.warning(f"Failed to parse backend JSON: {e}")
                logger.debug(f"Raw content: {content[:500]}")
                return {}
        
        except Exception as e:
            logger.error(f"Error generating backend code: {e}")
            traceback.print_exc()
            return {}


def backend_generator_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """LangGraph node for backend generation using Gemini 2.5 Pro"""
    generator = BackendGenerator()
    
    try:
        # Safely get requirements and ensure it's a dict
        requirements = state.get("requirements", {})
        if not isinstance(requirements, dict):
            requirements = {}
        
        tech_stack = state.get("tech_stack", {})
        if not isinstance(tech_stack, dict):
            tech_stack = {}
        
        architecture = state.get("architecture", {})
        if not isinstance(architecture, dict):
            architecture = {}
        
        code_files = generator.generate_code(
            requirements,
            tech_stack,
            architecture,
        )
        
        generated_code = state.get("generated_code", {})
        if code_files and isinstance(code_files, dict) and not code_files.get("error"):
            generated_code.update(code_files)
        
        return {
            "generated_code": generated_code,
            "logs": [
                {
                    "phase": "backend_generation",
                    "message": f"Generated {len(code_files)} backend files using Gemini 2.5 Pro",
                    "timestamp": state.get("timestamp"),
                }
            ],
        }
    except Exception as e:
        logger.error(f"Backend generation node error: {e}")
        traceback.print_exc()
        return {
            "generated_code": state.get("generated_code", {}),
            "logs": [
                {
                    "phase": "backend_generation",
                    "message": f"Backend generation failed: {str(e)}",
                    "timestamp": state.get("timestamp"),
                }
            ],
            "errors": state.get("errors", []) + [str(e)]
        }
