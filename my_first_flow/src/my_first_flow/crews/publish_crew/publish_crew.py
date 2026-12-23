from crewai import Agent, Crew, Process, Task
from crewai.agents.agent_builder.base_agent import BaseAgent
from crewai.project import CrewBase, agent, crew, task

from my_first_flow.converters import RepairingConverter
from my_first_flow.llms import build_llm
from my_first_flow.models import PublishReceipt


@CrewBase
class PublishCrew:
    """Saves a finished brief to Notion through CrewAI AMP."""

    agents: list[BaseAgent]
    tasks: list[Task]

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    @agent
    def publisher(self) -> Agent:
        return Agent(
            config=self.agents_config["publisher"],  # type: ignore[index]
            llm=build_llm("publisher"),
            max_iter=6,
        )

    @task
    def publish_task(self) -> Task:
        return Task(
            config=self.tasks_config["publish_task"],  # type: ignore[index]
            output_pydantic=PublishReceipt,
            converter_cls=RepairingConverter,
        )

    @crew
    def crew(self) -> Crew:
        return Crew(agents=self.agents, tasks=self.tasks, process=Process.sequential)
