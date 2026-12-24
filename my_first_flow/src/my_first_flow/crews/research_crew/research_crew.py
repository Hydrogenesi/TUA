from crewai import Agent, Crew, Process, Task
from crewai.agents.agent_builder.base_agent import BaseAgent
from crewai.project import CrewBase, agent, crew, task

from my_first_flow.converters import RepairingConverter
from my_first_flow.guardrails import brief_guardrail, findings_guardrail
from my_first_flow.llms import build_llm
from my_first_flow.models import BriefDraft, ResearchFindings
from my_first_flow.tools.source_search import SourceSearchTool


@CrewBase
class ResearchCrew:
    """Finds evidence, then writes a brief from it."""

    agents: list[BaseAgent]
    tasks: list[Task]

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    def __init__(self, search_tool: SourceSearchTool, max_sources: int) -> None:
        self.search_tool = search_tool
        self.max_sources = max_sources

    @agent
    def researcher(self) -> Agent:
        return Agent(
            config=self.agents_config["researcher"],  # type: ignore[index]
            llm=build_llm("researcher"),
            tools=[self.search_tool],
            max_iter=12,
        )

    @agent
    def writer(self) -> Agent:
        return Agent(
            config=self.agents_config["writer"],  # type: ignore[index]
            llm=build_llm("writer"),
        )

    @task
    def research_task(self) -> Task:
        return Task(
            config=self.tasks_config["research_task"],  # type: ignore[index]
            output_pydantic=ResearchFindings,
            converter_cls=RepairingConverter,
            guardrail=findings_guardrail(self.search_tool.retrieved, self.max_sources),
        )

    @task
    def writing_task(self) -> Task:
        research = self.research_task()
        return Task(
            config=self.tasks_config["writing_task"],  # type: ignore[index]
            context=[research],
            output_pydantic=BriefDraft,
            converter_cls=RepairingConverter,
            guardrail=brief_guardrail(lambda: research.output),
        )

    @crew
    def crew(self) -> Crew:
        return Crew(agents=self.agents, tasks=self.tasks, process=Process.sequential)
