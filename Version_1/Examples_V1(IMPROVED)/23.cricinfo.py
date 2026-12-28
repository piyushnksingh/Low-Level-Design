
import uuid
from abc import ABC, abstractmethod
from enum import Enum
from typing import Dict, List, Optional


# ============================================================
# 1. ENUMS
# ============================================================

class MatchStatus(Enum):
    SCHEDULED = "SCHEDULED"
    LIVE = "LIVE"
    IN_BREAK = "IN_BREAK"
    FINISHED = "FINISHED"


class WicketType(Enum):
    BOWLED = "BOWLED"
    CAUGHT = "CAUGHT"
    LBW = "LBW"
    RUN_OUT = "RUN_OUT"
    STUMPED = "STUMPED"
    HIT_WICKET = "HIT_WICKET"


class ExtraType(Enum):
    WIDE = "WIDE"
    NO_BALL = "NO_BALL"
    BYE = "BYE"
    LEG_BYE = "LEG_BYE"


# ============================================================
# 2. PLAYER AND TEAM
# ============================================================

class PlayerStats:
    def __init__(self):
        self.runs = 0
        self.balls_faced = 0
        self.wickets = 0
        self.runs_conceded = 0

    def __str__(self):
        return (
            f"Runs: {self.runs} ({self.balls_faced} balls), "
            f"Wickets: {self.wickets}"
        )


class Player:
    def __init__(self, player_id: str, name: str):
        self.player_id = player_id
        self.name = name
        self.stats = PlayerStats()


class Team:
    def __init__(self, team_id: str, name: str, players: List[Player]):
        self.team_id = team_id
        self.name = name
        self.players = players


# ============================================================
# 3. WICKET
# ============================================================

class Wicket:
    def __init__(
        self,
        wicket_type: WicketType,
        player_out: Player,
        fielder: Optional[Player] = None
    ):
        self.wicket_type = wicket_type
        self.player_out = player_out
        self.fielder = fielder


# ============================================================
# 4. BALL + BUILDER
# ============================================================

class Ball:
    def __init__(self, builder):
        self.bowler = builder._bowler
        self.batsman = builder._batsman
        self.bat_runs = builder._bat_runs
        self.extra_type = builder._extra_type
        self.extra_runs = builder._extra_runs
        self.wicket = builder._wicket
        self.commentary = builder._commentary

    @property
    def total_runs(self) -> int:
        # Wide and no-ball each carry a mandatory one-run penalty.
        penalty = 1 if self.extra_type in (
            ExtraType.WIDE, ExtraType.NO_BALL
        ) else 0

        return self.bat_runs + self.extra_runs + penalty

    def is_wicket(self) -> bool:
        return self.wicket is not None

    def is_boundary(self) -> bool:
        # Only runs scored off the bat count as batting boundaries.
        return self.bat_runs in (4, 6)

    def counts_as_ball_faced(self) -> bool:
        # No-ball counts as faced; wide does not.
        return self.extra_type != ExtraType.WIDE

    def is_legal_delivery(self) -> bool:
        return self.extra_type not in (
            ExtraType.WIDE, ExtraType.NO_BALL
        )

    class Builder:
        def __init__(self):
            self._bowler = None
            self._batsman = None
            self._bat_runs = 0
            self._extra_type = None
            self._extra_runs = 0
            self._wicket = None
            self._commentary = None

        def bowled_by(self, player):
            self._bowler = player
            return self

        def faced_by(self, player):
            self._batsman = player
            return self

        def with_bat_runs(self, runs: int):
            self._bat_runs = runs
            return self

        def with_extra(self, extra_type: ExtraType, runs: int = 0):
            self._extra_type = extra_type
            self._extra_runs = runs
            return self

        def with_wicket(self, wicket: Wicket):
            self._wicket = wicket
            return self

        def with_commentary(self, commentary: str):
            self._commentary = commentary
            return self

        def build(self):
            if self._bowler is None or self._batsman is None:
                raise ValueError("Bowler and batsman are required.")

            if self._bat_runs < 0 or self._extra_runs < 0:
                raise ValueError("Runs cannot be negative.")

            if self._extra_type is None and self._extra_runs > 0:
                raise ValueError("Extra type is required for extra runs.")

            if self._extra_type in (ExtraType.BYE, ExtraType.LEG_BYE):
                if self._bat_runs != 0:
                    raise ValueError("Byes/leg-byes cannot include bat runs.")

            if self._extra_type == ExtraType.WIDE and self._bat_runs != 0:
                raise ValueError("Wide cannot include bat runs.")

            if self._extra_type in (ExtraType.WIDE, ExtraType.NO_BALL):
                if self._extra_runs > 0:
                    raise ValueError(
                        "This simplified model does not support "
                        "additional wide/no-ball extras."
                    )

            if self._wicket is not None:
                if self._wicket.player_out != self._batsman:
                    raise ValueError(
                        "Player dismissed must match the batsman."
                    )

                if self._extra_type == ExtraType.WIDE:
                    if self._wicket.wicket_type not in (
                        WicketType.RUN_OUT,
                        WicketType.STUMPED,
                    ):
                        raise ValueError(
                            "This dismissal is not valid on a wide."
                        )

            return Ball(self)


# ============================================================
# 5. COMMENTARY MANAGER
# ============================================================

class CommentaryManager:
    def generate(self, ball: Ball) -> str:

        if ball.is_wicket():
            return (
                f"WICKET! {ball.wicket.player_out.name} is out "
                f"({ball.wicket.wicket_type.value})."
            )

        if ball.extra_type == ExtraType.WIDE:
            return "Wide delivery."

        if ball.extra_type == ExtraType.NO_BALL:
            return "No ball! Free hit coming up."

        if ball.extra_type == ExtraType.BYE:
            return f"{ball.extra_runs} bye(s)."

        if ball.extra_type == ExtraType.LEG_BYE:
            return f"{ball.extra_runs} leg-bye(s)."

        if ball.bat_runs == 6:
            return "SIX! That's out of the park!"

        if ball.bat_runs == 4:
            return f"FOUR! Excellent shot by {ball.batsman.name}!"

        if ball.bat_runs == 0:
            return "Dot ball."

        return f"{ball.bat_runs} run(s) scored."


# ============================================================
# 6. INNINGS
# ============================================================

class Innings:
    def __init__(self, batting_team: Team, bowling_team: Team):
        self.batting_team = batting_team
        self.bowling_team = bowling_team

        self.score = 0
        self.wickets = 0
        self.legal_balls = 0

        self.balls: List[Ball] = []
        self.commentary_manager = CommentaryManager()

    def add_ball(self, ball: Ball):

        # Update team score.
        self.score += ball.total_runs

        # Update batsman statistics.
        ball.batsman.stats.runs += ball.bat_runs

        if ball.counts_as_ball_faced():
            ball.batsman.stats.balls_faced += 1

        # Update bowler statistics.
        if ball.extra_type == ExtraType.WIDE:
            ball.bowler.stats.runs_conceded += ball.total_runs

        elif ball.extra_type == ExtraType.NO_BALL:
            # No-ball penalty + bat runs are charged to the bowler.
            ball.bowler.stats.runs_conceded += ball.bat_runs + 1

        elif ball.extra_type not in (ExtraType.BYE, ExtraType.LEG_BYE):
            ball.bowler.stats.runs_conceded += ball.bat_runs

        # Update legal deliveries.
        if ball.is_legal_delivery():
            self.legal_balls += 1

        # Update wicket statistics.
        if ball.is_wicket():
            self.wickets += 1

            # Run-outs are not credited to the bowler.
            if ball.wicket.wicket_type != WicketType.RUN_OUT:
                ball.bowler.stats.wickets += 1

        # Generate commentary and record the delivery.
        if ball.commentary is None:
            ball.commentary = self.commentary_manager.generate(ball)

        self.balls.append(ball)

    def get_overs(self) -> str:
        return f"{self.legal_balls // 6}.{self.legal_balls % 6}"

    def get_score_line(self) -> str:
        return f"{self.score}/{self.wickets} ({self.get_overs()} ov)"

    def is_all_out(self) -> bool:
        return self.wickets >= len(self.batting_team.players) - 1


# ============================================================
# 7. MATCH FORMAT STRATEGY
# ============================================================

class MatchFormatStrategy(ABC):

    @abstractmethod
    def total_innings(self) -> int:
        pass

    @abstractmethod
    def total_overs(self) -> int:
        pass


class T20FormatStrategy(MatchFormatStrategy):

    def total_innings(self) -> int:
        return 2

    def total_overs(self) -> int:
        return 20


class ODIFormatStrategy(MatchFormatStrategy):

    def total_innings(self) -> int:
        return 2

    def total_overs(self) -> int:
        return 50


# ============================================================
# 8. MATCH OBSERVER
# ============================================================

class MatchObserver(ABC):

    @abstractmethod
    def update(self, match, last_ball: Optional[Ball]):
        pass


class CommentaryDisplay(MatchObserver):

    def update(self, match, last_ball):
        if last_ball:
            print(f"[Commentary] {last_ball.commentary}")

        elif match.status == MatchStatus.FINISHED:
            print(f"[Commentary] {match.result_message}")


class ScorecardDisplay(MatchObserver):

    def update(self, match, last_ball):
        if match.status == MatchStatus.FINISHED:
            print(f"[Scorecard] FINAL: {match.result_message}")
            return

        innings = match.get_current_innings()

        print(
            f"[Scorecard] {innings.batting_team.name}: "
            f"{innings.get_score_line()}"
        )


class WicketAndBoundaryAlert(MatchObserver):

    def update(self, match, last_ball):
        if last_ball is None:
            return

        if last_ball.is_wicket():
            print(
                f"[Alert] WICKET! "
                f"{last_ball.wicket.player_out.name} is out."
            )

        elif last_ball.is_boundary():
            print(f"[Alert] BOUNDARY! {last_ball.bat_runs} runs.")


# ============================================================
# 9. MATCH STATE
# ============================================================

class MatchState(ABC):

    @abstractmethod
    def start(self, match):
        pass

    @abstractmethod
    def process_ball(self, match, ball):
        pass

    @abstractmethod
    def start_next_innings(self, match):
        pass


class ScheduledState(MatchState):

    def start(self, match):
        match.set_state(LiveState())
        match.notify_observers(None)

    def process_ball(self, match, ball):
        raise ValueError("Match has not started.")

    def start_next_innings(self, match):
        raise ValueError("Match has not started.")


class LiveState(MatchState):

    def start(self, match):
        raise ValueError("Match is already live.")

    def process_ball(self, match, ball):
        innings = match.get_current_innings()
        innings.add_ball(ball)

        match.notify_observers(ball)

        self._check_match_progress(match)

    def start_next_innings(self, match):
        raise ValueError("Current innings has not finished.")

    def _is_innings_over(self, match, innings):
        all_out = innings.is_all_out()

        max_overs = match.format_strategy.total_overs()

        overs_done = (
            max_overs > 0
            and innings.legal_balls >= max_overs * 6
        )

        return all_out or overs_done

    def _check_match_progress(self, match):
        innings = match.get_current_innings()

        # Check whether the batting team has achieved its target.
        if len(match.innings) > 1:
            target = match.innings[0].score + 1

            if innings.score >= target:
                remaining = (
                    len(innings.batting_team.players)
                    - 1 - innings.wickets
                )

                match.declare_winner(
                    innings.batting_team,
                    f"won by {remaining} wickets"
                )
                return

        if not self._is_innings_over(match, innings):
            return

        # Final innings completed.
        if len(match.innings) == match.format_strategy.total_innings():
            match._decide_result()
            return

        # More innings remain.
        match.set_state(InBreakState())
        match.notify_observers(None)


class InBreakState(MatchState):

    def start(self, match):
        raise ValueError("Match has already started.")

    def process_ball(self, match, ball):
        raise ValueError("Cannot process a ball during innings break.")

    def start_next_innings(self, match):
        previous = match.get_current_innings()

        match.innings.append(
            Innings(previous.bowling_team, previous.batting_team)
        )

        match.set_state(LiveState())
        match.notify_observers(None)


class FinishedState(MatchState):

    def start(self, match):
        raise ValueError("Match is already finished.")

    def process_ball(self, match, ball):
        raise ValueError("Cannot process a ball after match completion.")

    def start_next_innings(self, match):
        raise ValueError("Match is already finished.")


# ============================================================
# 10. MATCH
# ============================================================

class Match:

    def __init__(
        self,
        match_id: str,
        team1: Team,
        team2: Team,
        format_strategy: MatchFormatStrategy
    ):
        self.match_id = match_id
        self.team1 = team1
        self.team2 = team2

        self.format_strategy = format_strategy

        self.innings = [
            Innings(team1, team2)
        ]

        self.status = MatchStatus.SCHEDULED
        self.state: MatchState = ScheduledState()

        self.winner: Optional[Team] = None
        self.result_message = ""

        self.observers: List[MatchObserver] = []

    def set_state(self, state: MatchState):
        self.state = state

        if isinstance(state, ScheduledState):
            self.status = MatchStatus.SCHEDULED

        elif isinstance(state, LiveState):
            self.status = MatchStatus.LIVE

        elif isinstance(state, InBreakState):
            self.status = MatchStatus.IN_BREAK

        elif isinstance(state, FinishedState):
            self.status = MatchStatus.FINISHED

    def get_current_innings(self) -> Innings:
        return self.innings[-1]

    def start(self):
        self.state.start(self)

    def process_ball(self, ball: Ball):
        self.state.process_ball(self, ball)

    def start_next_innings(self):
        self.state.start_next_innings(self)

    def add_observer(self, observer: MatchObserver):
        self.observers.append(observer)

    def notify_observers(self, ball: Optional[Ball]):
        for observer in self.observers.copy():
            observer.update(self, ball)

    def declare_winner(self, winner: Optional[Team], message: str):
        self.winner = winner
        self.result_message = message

        self.set_state(FinishedState())
        self.notify_observers(None)

    def _decide_result(self):
        first_score = self.innings[0].score
        last_score = self.innings[-1].score

        if first_score == last_score:
            self.declare_winner(None, "Match tied")

        elif last_score > first_score:
            remaining = (
                len(self.innings[-1].batting_team.players)
                - 1 - self.innings[-1].wickets
            )

            self.declare_winner(
                self.innings[-1].batting_team,
                f"won by {remaining} wickets"
            )

        else:
            self.declare_winner(
                self.innings[0].batting_team,
                f"won by {first_score - last_score} runs"
            )


# ============================================================
# 11. CRICINFO SERVICE (FACADE + SINGLETON)
# ============================================================

class CricInfoService:

    _instance = None

    def __init__(self):
        if CricInfoService._instance is not None:
            raise RuntimeError("Use get_instance().")

        self.matches: Dict[str, Match] = {}

    @staticmethod
    def get_instance():
        if CricInfoService._instance is None:
            CricInfoService._instance = CricInfoService()

        return CricInfoService._instance

    def create_match(self, team1, team2, format_strategy):
        match_id = uuid.uuid4().hex[:8]

        match = Match(
            match_id,
            team1,
            team2,
            format_strategy
        )

        self.matches[match_id] = match
        return match

    def get_match(self, match_id):
        match = self.matches.get(match_id)

        if match is None:
            raise ValueError(f"Unknown match: {match_id}")

        return match

    def start_match(self, match_id):
        self.get_match(match_id).start()

    def process_ball(self, match_id, ball):
        self.get_match(match_id).process_ball(ball)

    def start_next_innings(self, match_id):
        self.get_match(match_id).start_next_innings()

    def subscribe(self, match_id, observer):
        self.get_match(match_id).add_observer(observer)


# ============================================================
# 12. DEMO
# ============================================================

def make_team(name, player_names):
    players = [
        Player(uuid.uuid4().hex[:6], player_name)
        for player_name in player_names
    ]

    return Team(uuid.uuid4().hex[:6], name, players)


def main():
    service = CricInfoService.get_instance()

    india = make_team(
        "India",
        ["Rohit", "Kohli", "Pant", "Bumrah", "Shami"]
    )

    australia = make_team(
        "Australia",
        ["Warner", "Smith", "Maxwell", "Cummins", "Starc"]
    )

    match = service.create_match(
        india,
        australia,
        T20FormatStrategy()
    )

    service.subscribe(match.match_id, CommentaryDisplay())
    service.subscribe(match.match_id, ScorecardDisplay())
    service.subscribe(match.match_id, WicketAndBoundaryAlert())

    service.start_match(match.match_id)

    # Four runs off the bat.
    service.process_ball(
        match.match_id,
        Ball.Builder()
        .bowled_by(australia.players[3])
        .faced_by(india.players[0])
        .with_bat_runs(4)
        .build()
    )

    # One wide.
    service.process_ball(
        match.match_id,
        Ball.Builder()
        .bowled_by(australia.players[3])
        .faced_by(india.players[0])
        .with_extra(ExtraType.WIDE)
        .build()
    )

    # No-ball + two runs off the bat.
    service.process_ball(
        match.match_id,
        Ball.Builder()
        .bowled_by(australia.players[3])
        .faced_by(india.players[0])
        .with_bat_runs(2)
        .with_extra(ExtraType.NO_BALL)
        .build()
    )

    # Two leg-byes.
    service.process_ball(
        match.match_id,
        Ball.Builder()
        .bowled_by(australia.players[3])
        .faced_by(india.players[0])
        .with_extra(ExtraType.LEG_BYE, 2)
        .build()
    )

    innings = match.get_current_innings()

    print("\nFinal score:", innings.get_score_line())
    print("Rohit stats:", india.players[0].stats)

    print(
        "Bowler runs conceded:",
        australia.players[3].stats.runs_conceded
    )


if __name__ == "__main__":
    main()
