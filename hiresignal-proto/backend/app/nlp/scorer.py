"""
Scorer module: Compute 4-signal score for resume screening.
Signals: Semantic (SBERT), TF-IDF, Skills match, Years of Experience
"""

import math
import re
from datetime import date
from typing import Optional, Dict, List, Tuple
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from app.nlp.embeddings import EmbeddingsManager
from app.nlp.skill_extractor import extract_skills


class ResumeScorer:
    """Score resumes against job descriptions using 4 signals"""
    
    def __init__(self):
        self.tfidf_vectorizer = None
    
    def score_single(
        self,
        jd_text: str,
        resume_text: str,
        jd_skills: List[str],
        jd_yoe: Optional[float],
        weights: Dict[str, float],
        jd_embedding: Optional[np.ndarray] = None
    ) -> Dict:
        """
        Score a single resume against a JD.
        
        Returns:
        {
            'score_semantic': float,
            'score_tfidf': float,
            'score_skills': float,
            'score_experience': float,
            'final_score': float,
            'matched_skills': list,
            'missing_skills': list,
            'years_experience_detected': float or None,
        }
        """
        matched_skills, missing_skills, inferred_skills = self._compute_skill_match(jd_skills, resume_text)
        years_experience = self._extract_yoe_from_resume(resume_text)
        
        # Signal 1: Semantic - use sliding window for long resumes
        if jd_embedding is None:
            jd_embedding = EmbeddingsManager.encode_sync(jd_text)
        
        # For long resumes, use sliding window encoding to capture all content
        resume_embedding = self._encode_with_window(resume_text)
        score_semantic = float(cosine_similarity([jd_embedding], [resume_embedding])[0][0])
        score_semantic = max(0.0, min(1.0, score_semantic))
        
        # Signal 2: TF-IDF (compute locally for single screen)
        score_tfidf = self._compute_tfidf_score(jd_text, resume_text)
        
        # Signal 3: Skills
        if not jd_skills:
            score_skills = 0.5  # Neutral if no skills in JD
        else:
            score_skills = self._compute_skill_score(
                matched_count=len(matched_skills),
                inferred_count=len(inferred_skills),
                jd_skill_count=len(jd_skills),
                jd_yoe=jd_yoe,
            )
        
        # Signal 4: Experience
        score_experience = self._compute_experience_score(years_experience, jd_yoe)
        
        final_score = self._compute_final_score(
            score_semantic=score_semantic,
            score_tfidf=score_tfidf,
            score_skills=score_skills,
            score_experience=score_experience,
            jd_yoe=jd_yoe,
            weights=weights,
        )
        
        return {
            'score_semantic': round(score_semantic, 4),
            'score_tfidf': round(score_tfidf, 4),
            'score_skills': round(score_skills, 4),
            'score_experience': round(score_experience, 4),
            'final_score': final_score,
            'matched_skills': sorted(matched_skills),
            'missing_skills': sorted(missing_skills),
            'years_experience_detected': years_experience,
        }
    
    def score_batch(
        self,
        jd_text: str,
        resume_texts: List[str],
        jd_skills: List[str],
        jd_yoe: Optional[float],
        weights: Dict[str, float]
    ) -> List[Dict]:
        """
        Score multiple resumes in batch.
        Uses pre-computed embeddings and TF-IDF for efficiency.
        """
        # Encode JD once
        jd_embedding = EmbeddingsManager.encode_sync(jd_text)
        
        # Batch encode all resumes
        resume_embeddings = EmbeddingsManager.encode_batch_sync(resume_texts)
        
        # Compute all semantic scores
        semantic_scores = cosine_similarity([jd_embedding], resume_embeddings)[0]
        
        # Fit TF-IDF on JD + all resumes
        all_texts = [jd_text] + resume_texts
        vectorizer = TfidfVectorizer(
            stop_words='english',
            ngram_range=(1, 2),
            max_features=10000,
            sublinear_tf=True
        )
        tfidf_matrix = vectorizer.fit_transform(all_texts)
        tfidf_scores = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:])[0]
        
        # Score each resume
        results = []
        for i, resume_text in enumerate(resume_texts):
            score_semantic = float(semantic_scores[i])
            score_semantic = max(0.0, min(1.0, score_semantic))
            
            score_tfidf = float(tfidf_scores[i])
            score_tfidf = max(0.0, min(1.0, score_tfidf))
            
            matched_skills, missing_skills, inferred_skills = self._compute_skill_match(jd_skills, resume_text)
            years_experience = self._extract_yoe_from_resume(resume_text)
            
            if not jd_skills:
                score_skills = 0.5
            else:
                score_skills = self._compute_skill_score(
                    matched_count=len(matched_skills),
                    inferred_count=len(inferred_skills),
                    jd_skill_count=len(jd_skills),
                    jd_yoe=jd_yoe,
                )
            
            score_experience = self._compute_experience_score(years_experience, jd_yoe)
            
            final_score = self._compute_final_score(
                score_semantic=score_semantic,
                score_tfidf=score_tfidf,
                score_skills=score_skills,
                score_experience=score_experience,
                jd_yoe=jd_yoe,
                weights=weights,
            )
            
            results.append({
                'score_semantic': round(score_semantic, 4),
                'score_tfidf': round(score_tfidf, 4),
                'score_skills': round(score_skills, 4),
                'score_experience': round(score_experience, 4),
                'final_score': final_score,
                'matched_skills': sorted(matched_skills),
                'missing_skills': sorted(missing_skills),
                'years_experience_detected': years_experience,
            })
        
        return results
    
    def _compute_skill_match(self, jd_skills: List[str], resume_text: str) -> tuple:
        """Compute exact matched, missing, and inferred skills."""
        jd_skill_set = set(jd_skills)
        resume_skills = set(extract_skills(resume_text))
        resume_text_lower = resume_text.lower()

        matched = jd_skill_set & resume_skills
        missing = jd_skill_set - resume_skills

        inferred = set()
        for skill in missing:
            if self._has_inferred_skill_evidence(skill, resume_text_lower, resume_skills):
                inferred.add(skill)

        return list(matched), list(missing), list(inferred)

    def _compute_skill_score(
        self,
        matched_count: int,
        inferred_count: int,
        jd_skill_count: int,
        jd_yoe: Optional[float],
    ) -> float:
        """
        Compute skill score with capped inference credit.
        Inferred skills are partial credit only, with stronger allowance for fresher roles.
        """
        if jd_skill_count <= 0:
            return 0.5

        exact_ratio = matched_count / jd_skill_count
        inferred_ratio = inferred_count / jd_skill_count

        # Fresher roles: allow some adjacent-skill credit from certs/courses/projects.
        if jd_yoe is not None and jd_yoe <= 1.0:
            bonus = min(0.20, inferred_ratio * 0.45)
        else:
            bonus = min(0.10, inferred_ratio * 0.25)

        return max(0.0, min(1.0, exact_ratio + bonus))

    def _has_inferred_skill_evidence(self, skill: str, resume_text_lower: str, resume_skills: set) -> bool:
        """
        Infer likely exposure to a missing skill from nearby evidence.
        This is intentionally conservative: explicit match still gets full credit.
        """
        skill_key = skill.strip().lower()

        ai_course_markers = (
            'certification', 'certificate', 'course', 'coursera', 'udemy',
            'nptel', 'ai cert', 'machine learning', 'deep learning',
            'generative ai', 'llm'
        )
        has_ai_course_signal = any(marker in resume_text_lower for marker in ai_course_markers)

        def has_any(tokens: Tuple[str, ...]) -> bool:
            return any(token in resume_text_lower for token in tokens)

        if skill_key in ('git',):
            return ('github' in resume_text_lower) or ('github' in resume_skills)

        if skill_key in ('langchain',):
            return has_ai_course_signal and has_any(('llm', 'rag', 'chatbot', 'genai', 'prompt'))

        if skill_key in ('rag', 'pipeline'):
            return has_any(('retrieval', 'vector', 'embedding', 'llm', 'chatbot'))

        if skill_key in ('vector database',):
            return has_any(('faiss', 'chroma', 'pinecone', 'weaviate', 'vector', 'embedding'))

        if skill_key in ('scikit-learn',):
            return has_any(('machine learning', 'ml model', 'classification', 'regression'))

        if skill_key in ('fastapi', 'flask'):
            return has_any(('rest api', 'backend api', 'api development', 'python backend'))

        if skill_key in ('postgresql',):
            return has_any(('sql', 'database', 'dbms', 'relational database', 'mysql', 'sqlite'))

        if skill_key in ('docker',):
            return has_any(('container', 'containerization', 'kubernetes', 'deployment', 'devops'))

        return False
    
    def _compute_tfidf_score(self, jd_text: str, resume_text: str) -> float:
        """Compute TF-IDF cosine similarity"""
        try:
            vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1, 2), max_features=5000)
            matrix = vectorizer.fit_transform([jd_text, resume_text])
            score = cosine_similarity(matrix[0:1], matrix[1:])[0][0]
            return float(score)
        except:
            return 0.5  # Default neutral score

    def _compute_final_score(
        self,
        score_semantic: float,
        score_tfidf: float,
        score_skills: float,
        score_experience: float,
        jd_yoe: Optional[float],
        weights: Dict[str, float],
    ) -> float:
        """
        Compute JD-aware final score.
        For fresher roles, prioritize semantic + skills fit and de-emphasize sparse keyword overlap.
        """
        effective_weights = self._get_effective_weights(jd_yoe, weights)
        base_score = (
            effective_weights['semantic'] * score_semantic
            + effective_weights['tfidf'] * score_tfidf
            + effective_weights['skills'] * score_skills
            + effective_weights['experience'] * score_experience
        )

        if jd_yoe is not None and jd_yoe <= 1.0:
            # Fresher-friendly bonus: reward strong must-have skill coverage and semantic fit.
            skills_bonus = max(0.0, score_skills - 0.75) * 0.40
            semantic_bonus = max(0.0, score_semantic - 0.40) * 0.20
            base_score += min(0.15, skills_bonus + semantic_bonus)

        return round(max(0.0, min(1.0, base_score)), 4)

    def _get_effective_weights(self, jd_yoe: Optional[float], weights: Dict[str, float]) -> Dict[str, float]:
        """Return normalized effective weights. For fresher roles, reduce TF-IDF dominance."""
        if jd_yoe is not None and jd_yoe <= 1.0:
            effective = {
                'semantic': 0.35,
                'tfidf': 0.05,
                'skills': 0.45,
                'experience': 0.15,
            }
        else:
            effective = {
                'semantic': float(weights.get('semantic', 0.40)),
                'tfidf': float(weights.get('tfidf', 0.30)),
                'skills': float(weights.get('skills', 0.20)),
                'experience': float(weights.get('experience', 0.10)),
            }

        total = sum(effective.values())
        if total <= 0:
            return {'semantic': 0.40, 'tfidf': 0.30, 'skills': 0.20, 'experience': 0.10}

        return {k: v / total for k, v in effective.items()}
    
    def _compute_experience_score(self, resume_yoe: Optional[float], jd_yoe: Optional[float]) -> float:
        """Compute experience signal score"""
        if jd_yoe is None:
            return 0.5  # Neutral
        if resume_yoe is None:
            return 0.5  # Neutral

        # Fresher / junior roles (0-1 years) should not penalize short internships.
        if jd_yoe <= 1.0:
            if resume_yoe <= 1.5:
                return 1.0
            return 0.8
        
        if resume_yoe >= jd_yoe:
            return 1.0
        elif resume_yoe >= jd_yoe * 0.75:
            return 0.7
        elif resume_yoe >= jd_yoe * 0.5:
            return 0.4
        else:
            return 0.1
    
    def _extract_yoe_from_resume(self, text: str) -> Optional[float]:
        """Extract years of experience from resume text"""
        # Prefer timeline-based extraction from the work section so internship durations
        # are measured in months instead of overestimated from broad "N years" mentions.
        normalized = text.replace('–', '-').replace('—', '-').replace('−', '-')
        lines = [ln.strip() for ln in normalized.splitlines() if ln.strip()]

        work_lines = self._extract_work_section_lines(lines)
        candidate_lines = work_lines if work_lines else lines

        intervals: List[Tuple[int, int]] = []
        explicit_months = 0.0

        for idx, line in enumerate(candidate_lines):
            prev_line = candidate_lines[idx - 1] if idx > 0 else ""
            next_line = candidate_lines[idx + 1] if idx + 1 < len(candidate_lines) else ""
            if not work_lines and not self._line_looks_like_work_timeline(line, prev_line, next_line):
                continue

            intervals.extend(self._extract_date_intervals_from_line(line))
            explicit_months += self._extract_explicit_month_duration(line)
            explicit_months += self._extract_single_month_role_duration(line)
            explicit_months += self._extract_standalone_month_year_duration(line)

        months_from_intervals = 0
        if intervals:
            merged = self._merge_month_intervals(intervals)
            months_from_intervals = sum((end - start + 1) for start, end in merged)

        total_months = months_from_intervals + int(round(explicit_months))
        if total_months > 0:
            years = round(total_months / 12.0, 2)
            return min(max(years, 0.0), 40.0)

        # Fallback to explicit years mentions only when no timeline evidence exists.
        direct_patterns = [
            r'(\d+(?:\.\d+)?)\s*(?:\+\s*)?(?:years?|yrs?)\s+(?:of\s+)?experience',
            r'(\d+(?:\.\d+)?)\s*\+\s*(?:years?|yrs?)',
        ]

        for pattern in direct_patterns:
            matches = re.findall(pattern, normalized, re.IGNORECASE)
            if matches:
                try:
                    years = float(matches[0])
                    return min(max(years, 0.0), 40.0)
                except Exception:
                    continue

        return None

    def _extract_work_section_lines(self, lines: List[str]) -> List[str]:
        """Return lines inside the work-experience section when a clear heading exists."""
        start_idx = None
        for i, line in enumerate(lines):
            low = line.lower().strip()
            if re.match(r'^(work\s+experience|professional\s+experience|experience|employment|internships?)\s*$', low):
                start_idx = i + 1
                break

        if start_idx is None:
            return []

        end_heading_pattern = re.compile(
            r'^(education|projects?|skills?|certifications?|achievements?|summary|profile|publications?)\s*$',
            re.IGNORECASE,
        )

        collected: List[str] = []
        for line in lines[start_idx:]:
            if end_heading_pattern.match(line.strip()):
                break
            collected.append(line)

        return collected

    def _extract_explicit_month_duration(self, line: str) -> float:
        """Extract direct month durations such as '2 months internship'."""
        month_matches = re.findall(
            r'(\d+(?:\.\d+)?)\s*(?:months?|mos?)\b(?:\s*(?:of\s+)?(?:internship|experience))?',
            line,
            re.IGNORECASE,
        )
        if not month_matches:
            return 0.0

        total = 0.0
        for m in month_matches:
            try:
                total += float(m)
            except Exception:
                continue
        return max(0.0, min(total, 120.0))

    def _extract_single_month_role_duration(self, line: str) -> float:
        """If a role line has only one month-year token and no range, treat it as 1 month."""
        lower_line = line.lower()
        if '-' in lower_line or ' to ' in lower_line:
            return 0.0

        role_keywords = (
            'intern', 'engineer', 'developer', 'analyst', 'consultant',
            'associate', 'specialist', 'manager', 'lead'
        )
        if not any(k in lower_line for k in role_keywords):
            return 0.0

        month_year_tokens = re.findall(
            r'\b(?:jan|january|feb|february|mar|march|apr|april|may|jun|june|jul|july|aug|august|sep|sept|september|oct|october|nov|november|dec|december)\s+((?:19|20)\d{2})\b',
            line,
            re.IGNORECASE,
        )
        if len(month_year_tokens) == 1:
            return 1.0

        return 0.0

    def _extract_standalone_month_year_duration(self, line: str) -> float:
        """Count standalone month-year tokens not part of a date range as 1 month each."""
        lower_line = line.lower()
        role_keywords = (
            'intern', 'engineer', 'developer', 'analyst', 'consultant',
            'associate', 'specialist', 'manager', 'lead'
        )
        if not any(k in lower_line for k in role_keywords):
            return 0.0

        month_year_regex = re.compile(
            r'\b(?:jan|january|feb|february|mar|march|apr|april|may|jun|june|jul|july|aug|august|sep|sept|september|oct|october|nov|november|dec|december)\s+(?:19|20)\d{2}\b',
            re.IGNORECASE,
        )
        range_regex = re.compile(
            r'\b(?:jan|january|feb|february|mar|march|apr|april|may|jun|june|jul|july|aug|august|sep|sept|september|oct|october|nov|november|dec|december)\s+(?:19|20)\d{2}\s*(?:-|to)\s*(?:(?:jan|january|feb|february|mar|march|apr|april|may|jun|june|jul|july|aug|august|sep|sept|september|oct|october|nov|november|dec|december)\s+(?:19|20)\d{2}|present|current|now|ongoing|till\s+date)\b',
            re.IGNORECASE,
        )

        month_tokens = list(month_year_regex.finditer(line))
        if not month_tokens:
            return 0.0

        range_spans = [m.span() for m in range_regex.finditer(line)]
        standalone = 0
        for token in month_tokens:
            t_start, t_end = token.span()
            in_range = any(r_start <= t_start and t_end <= r_end for r_start, r_end in range_spans)
            if not in_range:
                standalone += 1

        return float(standalone)

    def _line_looks_like_work_timeline(self, line: str, prev_line: str, next_line: str) -> bool:
        """Heuristic filter to avoid counting education/project date ranges as work experience."""
        line_lower = line.lower()
        adjacent_lower = f"{prev_line} {next_line}".lower()

        has_timeline = bool(re.search(
            r'\b(?:jan|january|feb|february|mar|march|apr|april|may|jun|june|jul|july|aug|august|sep|sept|september|oct|october|nov|november|dec|december)\s+(?:19|20)\d{2}\b|\b(?:19|20)\d{2}\s*(?:-|to)\s*(?:19|20)\d{2}\b',
            line,
            flags=re.IGNORECASE,
        ))

        work_keywords = (
            "work experience", "experience", "employment", "intern", "engineer", "developer", "analyst",
            "manager", "consultant", "associate", "specialist", "lead"
        )
        has_work_hint = any(k in line_lower for k in work_keywords)

        if any(k in line_lower for k in (
            "education", "university", "college", "school", "bachelor", "master",
            "cgpa", "gpa", "semester", "b.tech", "iit", "hsc", "ssc"
        )):
            return has_work_hint and has_timeline

        if has_work_hint:
            return True
        return has_timeline and any(k in adjacent_lower for k in work_keywords)

    def _extract_date_intervals_from_line(self, line: str) -> List[Tuple[int, int]]:
        """Extract month-index intervals from a resume line containing timeline text."""
        month_pattern = r'(jan|january|feb|february|mar|march|apr|april|may|jun|june|jul|july|aug|august|sep|sept|september|oct|october|nov|november|dec|december)'
        year_pattern = r'((?:19|20)\d{2})'
        present_pattern = r'(present|current|now|ongoing|till\s+date)'
        sep_pattern = r'(?:\s*-\s*|\s+to\s+)'

        intervals: List[Tuple[int, int]] = []

        month_to_month = re.finditer(
            rf'\b{month_pattern}\s+{year_pattern}{sep_pattern}(?:{month_pattern}\s+{year_pattern}|{present_pattern})\b',
            line,
            flags=re.IGNORECASE,
        )
        for m in month_to_month:
            sm = m.group(1)
            sy = m.group(2)
            em = m.group(3)
            ey = m.group(4)
            present = m.group(5)

            start = self._to_month_index(sy, sm)
            if start is None:
                continue

            if present:
                today = date.today()
                end = self._to_month_index(str(today.year), str(today.month))
            else:
                end = self._to_month_index(ey, em)

            if end is not None and end >= start:
                intervals.append((start, end))

        role_hint = re.search(
            r'\b(intern|engineer|developer|analyst|consultant|associate|specialist|manager|lead|employment|experience)\b',
            line,
            flags=re.IGNORECASE,
        )
        education_hint = re.search(
            r'\b(education|university|college|school|bachelor|master|cgpa|gpa)\b',
            line,
            flags=re.IGNORECASE,
        )
        if role_hint and not education_hint:
            year_to_year = re.finditer(
                rf'\b{year_pattern}{sep_pattern}(?:{year_pattern}|{present_pattern})\b',
                line,
                flags=re.IGNORECASE,
            )
            for m in year_to_year:
                sy = m.group(1)
                ey = m.group(2)
                present = m.group(3)

                start = self._to_month_index(sy, '1')
                if start is None:
                    continue

                if present:
                    today = date.today()
                    end = self._to_month_index(str(today.year), str(today.month))
                else:
                    end = self._to_month_index(ey, '12')

                if end is not None and end >= start:
                    intervals.append((start, end))

        return intervals

    def _to_month_index(self, year: Optional[str], month: Optional[str]) -> Optional[int]:
        """Convert year/month input into a monotonically increasing month index."""
        if not year:
            return None

        try:
            y = int(year)
        except ValueError:
            return None

        month_map = {
            'jan': 1, 'january': 1,
            'feb': 2, 'february': 2,
            'mar': 3, 'march': 3,
            'apr': 4, 'april': 4,
            'may': 5,
            'jun': 6, 'june': 6,
            'jul': 7, 'july': 7,
            'aug': 8, 'august': 8,
            'sep': 9, 'sept': 9, 'september': 9,
            'oct': 10, 'october': 10,
            'nov': 11, 'november': 11,
            'dec': 12, 'december': 12,
        }

        m = 1
        if month:
            month_lower = month.strip().lower()
            if month_lower.isdigit():
                m = int(month_lower)
            else:
                m = month_map.get(month_lower, 1)

        if m < 1 or m > 12:
            return None

        return y * 12 + m

    def _merge_month_intervals(self, intervals: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
        """Merge overlapping month intervals to avoid double counting."""
        if not intervals:
            return []

        intervals = sorted(intervals, key=lambda item: item[0])
        merged: List[Tuple[int, int]] = [intervals[0]]

        for start, end in intervals[1:]:
            last_start, last_end = merged[-1]
            if start <= last_end + 1:
                merged[-1] = (last_start, max(last_end, end))
            else:
                merged.append((start, end))

        return merged
    
    def _encode_with_window(self, text: str, window_size: int = 512, stride: int = 256) -> np.ndarray:
        """
        For long resumes, encode in overlapping windows and take mean.
        This ensures content from all pages is included in semantic scoring.
        
        Args:
            text: Resume text to encode
            window_size: Number of words per window
            stride: Number of words between windows
        
        Returns:
            Mean embedding across all windows
        """
        words = text.split()
        
        # If text is short, encode directly
        if len(words) <= window_size:
            return EmbeddingsManager.encode_sync(text)
        
        # Split into overlapping chunks
        chunks = []
        for i in range(0, len(words), stride):
            chunk = " ".join(words[i:i+window_size])
            chunks.append(chunk)
            # If we've covered the end, break
            if i + window_size >= len(words):
                break
        
        # Encode all chunks
        try:
            embeddings = EmbeddingsManager.encode_batch_sync(chunks)
            # Mean pooling across all chunk embeddings
            mean_embedding = np.mean(embeddings, axis=0)
            return mean_embedding
        except Exception as e:
            # Fallback: encode full text
            return EmbeddingsManager.encode_sync(text)


# Singleton
scorer = ResumeScorer()
