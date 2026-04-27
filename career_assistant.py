import requests


class CareerAssistant:
    def __init__(self, api_key: str):
        self.api_key = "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"
        self.github_base_url = "https://api.github.com/users/{}/events/public"
        self.leetcode_api_url = "https://leetcode-stats-api.herokuapp.com/{}"
        self.openrouter_url = "https://openrouter.ai/api/v1/chat/completions"

    def fetch_github_context(self, username: str) -> str:
        try:
            clean_username = username.strip().replace("\\", "")
            response = requests.get(
                self.github_base_url.format(clean_username), timeout=10
            )
            response.raise_for_status()
            events = response.json()
            summary = []
            for event in events[:15]:
                repo_name = event.get("repo", {}).get("name", "Unknown Repo")
                event_type = event.get("type", "Activity")
                summary.append(f"- {event_type} in {repo_name}")
            return "\n".join(summary) if summary else "No recent public activity found."
        except Exception as e:
            return f"Error retrieving GitHub data: {str(e)}"

    def fetch_leetcode_context(self, username: str) -> str:
        try:
            clean_username = username.strip().replace("\\", "")
            response = requests.get(
                self.leetcode_api_url.format(clean_username), timeout=10
            )
            response.raise_for_status()
            data = response.json()
            if data.get("status") == "success":
                return (
                    f"Total Solved: {data['totalSolved']}\n"
                    f"Difficulty Breakdown: Easy: {data['easySolved']}, "
                    f"Medium: {data['mediumSolved']}, Hard: {data['hardSolved']}\n"
                    f"Acceptance Rate: {data['acceptanceRate']}%\n"
                    f"Ranking: {data['ranking']}"
                )
            return "LeetCode profile not found or private."
        except Exception as e:
            return f"Error retrieving LeetCode data: {str(e)}"

    def generate_professional_report(self, github_id: str, leetcode_id: str):
        print("\nFetching GitHub activity...")
        github_data = self.fetch_github_context(github_id)

        print("Fetching LeetCode stats...")
        leetcode_data = self.fetch_leetcode_context(leetcode_id)

        prompt = f"""Role: Senior Technical Career Coach
Task: Provide a structured DSA roadmap and project suggestions.Never answer out of interview topic.

GitHub Recent Activity:
{github_data}

LeetCode Performance Metrics:
{leetcode_data}

Requirements:
1. Gap Analysis: Identify technical gaps based on activity and solving ratios.
2. Structured Roadmap: 4-week progression focusing on specific algorithms.
3. Project Alignment: One advanced project bridging GitHub interests with DSA concepts.

Format with professional headings and clear bullet points."""

        print("Generating AI analysis...\n")
        try:
            response = requests.post(
                self.openrouter_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "openrouter/auto",
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=60,
            )
            response.raise_for_status()
            result = response.json()
            print("\n--- PROFESSIONAL DEVELOPMENT ANALYSIS ---\n")
            print(result["choices"][0]["message"]["content"])
        except requests.exceptions.HTTPError as e:
            print(f"HTTP Error: {e.response.status_code} - {e.response.text}")
        except requests.exceptions.ConnectionError:
            print("Connection error. Please check your internet connection.")
        except requests.exceptions.Timeout:
            print("Request timed out. The AI server took too long to respond.")
        except KeyError:
            print("Unexpected response format from OpenRouter API.")
        except Exception as e:
            print(f"Failed to generate report: {str(e)}")


def main():
    API_KEY = "your-openrouter-api-key-here"  # 🔑 Replace with your actual key

    print("=" * 45)
    print("   CAREER ASSISTANT — DSA Roadmap Generator")
    print("=" * 45)

    gh_user = input("\nEnter GitHub Username: ").strip()
    lc_user = input("Enter LeetCode Username: ").strip()

    if not gh_user or not lc_user:
        print("Error: Both GitHub and LeetCode usernames are required.")
        return

    assistant = CareerAssistant(API_KEY)
    assistant.generate_professional_report(gh_user, lc_user)


if __name__ == "__main__":
    main()