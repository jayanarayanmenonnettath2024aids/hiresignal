"""
JD Preprocessor: Clean JD, extract skills, YoE, assess quality.
"""

import re
from typing import Tuple, Optional, List, Dict
from app.nlp.skill_extractor import extract_skills
from app.nlp.cleaner import TextCleaner


class JDPreprocessor:
    """Preprocess and analyze job descriptions"""
    
    @staticmethod
    def preprocess(jd_text: str) -> Dict:
        """
        Preprocess JD: clean, extract skills, YoE, assess quality.
        Returns dict with cleaned_text, required_skills, nice_to_have, min_yoe, quality_score, is_vague.
        """
        # Clean boilerplate
        cleaned_text = TextCleaner.remove_boilerplate(jd_text)
        cleaned_text = TextCleaner.clean_text(cleaned_text)
        
        # Extract sections
        sections = TextCleaner.extract_sections(cleaned_text)
        
        # Extract skills by section
        required_skills, nice_to_have = JDPreprocessor._extract_skills_by_section(cleaned_text, sections)
        
        # Extract YoE
        min_yoe = JDPreprocessor._extract_yoe(cleaned_text)
        
        # Quality score
        quality_score = JDPreprocessor._compute_quality_score(cleaned_text, required_skills)
        is_vague = quality_score < 0.30
        
        return {
            'cleaned_text': cleaned_text,
            'required_skills': required_skills,
            'nice_to_have_skills': nice_to_have,
            'min_yoe': min_yoe,
            'quality_score': quality_score,
            'is_vague': is_vague,
        }
    
    @staticmethod
    def _extract_skills_by_section(text: str, sections: dict) -> Tuple[List[str], List[str]]:
        """Extract required vs nice-to-have skills"""
        required_skills: List[str] = []
        nice_to_have: List[str] = []

        # Inline marker handling for one-line JDs submitted from forms/apis.
        text_lower = text.lower()
        required_markers = ['required skills', 'must have', 'mandatory skills', 'required:']
        nice_markers = ['nice to have', 'good to have', 'preferred', 'bonus', 'optional']

        required_start = min([text_lower.find(m) for m in required_markers if text_lower.find(m) != -1], default=-1)
        nice_start = min([text_lower.find(m) for m in nice_markers if text_lower.find(m) != -1], default=-1)

        if required_start != -1:
            req_end = nice_start if nice_start != -1 and nice_start > required_start else len(text)
            required_segment = text[required_start:req_end]
            required_skills.extend(extract_skills(required_segment))

            if nice_start != -1 and nice_start > required_start:
                nice_segment = text[nice_start:]
                nice_to_have.extend(extract_skills(nice_segment))
        
        # Define section keywords
        required_keywords = ['required', 'must have', 'mandatory', 'should have']
        nice_keywords = ['nice to have', 'good to have', 'preferred', 'bonus', 'optional']
        
        # Check sections
        for section_name, section_text in sections.items():
            section_skills = extract_skills(section_text)
            
            if any(kw in section_name for kw in required_keywords):
                required_skills.extend(section_skills)
            elif any(kw in section_name for kw in nice_keywords):
                nice_to_have.extend(section_skills)
        
        # If no clear segmentation, extract all skills as required fallback.
        if not required_skills and not nice_to_have:
            all_skills = extract_skills(text)
            required_skills = all_skills
        
        required_set = set(required_skills)
        nice_set = set(nice_to_have)
        # Keep nice-to-have separate from required even if detected in both regions.
        nice_set -= required_set

        return sorted(list(required_set)), sorted(list(nice_set))
    
    @staticmethod
    def _extract_yoe(text: str) -> Optional[float]:
        """Extract minimum years of experience from JD"""
        # Explicit fresher wording implies effectively no minimum years barrier.
        if re.search(r'\b(fresher|freshers|entry\s*level|graduate\s*role|0\s*[-to]\s*1\s*years?)\b', text, re.IGNORECASE):
            return 0.0

        # Prioritize ranges before single-value patterns.
        range_match = re.search(r'(\d+)\s*(?:-|to)\s*(\d+)\s*years?', text, re.IGNORECASE)
        if range_match:
            lo = int(range_match.group(1))
            hi = int(range_match.group(2))
            years = min(lo, hi)
            return min(float(years), 40.0)

        patterns = [
            r'(?:minimum|at\s+least)\s+(\d+)\s*years?',
            r'(\d+)\+?\s*years?\s+(?:of\s+)?experience',
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                years = int(match.group(1))
                return min(float(years), 40.0)
        
        return None
    
    @staticmethod
    def _compute_quality_score(text: str, required_skills: List[str]) -> float:
        """
        Domain-agnostic quality scoring.
        A good JD has: specific skills, requirements section, measurable criteria.
        A vague JD has: only soft skills, no technical requirements, no specifics.
        
        Score factors:
        - Hard requirements signal (domain-agnostic extracted skills)
        - Structural signals (requirements section, experience mention, degree, responsibilities)
        - Soft skill noise reduction
        """
        text_lower = text.lower()
        words = text.split()
        total_words = len(words)

        if total_words == 0:
            return 0.0

        # Count hard requirements signals (domain-agnostic)
        hard_signals = len(required_skills)

        # Count structural signals (requirements section, experience mention, etc.)
        structural_signals = 0
        if re.search(r"\brequir|must.have|mandatory|essential\b", text_lower):
            structural_signals += 2
        if re.search(r"\b\d+\+?\s*years?\b", text_lower):
            structural_signals += 2
        if re.search(r"\bdegree|bachelor|master|b\.tech|mba|phd|certification\b", text_lower):
            structural_signals += 1
        if re.search(r"\bresponsibilit|duties|role|you.will|what.you\b", text_lower):
            structural_signals += 1
        if re.search(r"\bqualif|criteria|competenc|skill|knowledge\b", text_lower):
            structural_signals += 1

        # Soft skill noise count (reduce score if only vague soft skills)
        soft_skill_noise = sum(1 for phrase in [
            "team player", "communication skills", "self-starter", "passionate",
            "fast-paced", "go-getter", "dynamic", "motivated", "positive attitude",
            "hard working", "diligent", "reliable", "dependable", "proactive"
        ] if phrase in text_lower)

        # Quality formula:
        # hard_score: ratio of specific skills
        # structural_score: presence of job-specific markers
        # noise_penalty: reduce if too much vague language
        hard_score = min(hard_signals / max(total_words / 30, 1), 1.0)
        structural_score = min(structural_signals / 5, 1.0)
        noise_penalty = min(soft_skill_noise / 5, 0.3)

        # Combine scores
        quality = (hard_score * 0.6 + structural_score * 0.4) - noise_penalty
        quality = max(0.0, min(1.0, quality))

        return round(quality, 3)


def preprocess_jd(jd_text: str) -> Dict:
    """Convenience function"""
    return JDPreprocessor.preprocess(jd_text)
