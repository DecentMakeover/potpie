import pytest
import sys
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi import HTTPException

# Mock external dependencies before importing GithubService
sys.modules['aiohttp'] = MagicMock()

# Create a proper mock for chardet with __name__ attribute
chardet_mock = MagicMock()
chardet_mock.__name__ = 'chardet'
sys.modules['chardet'] = chardet_mock

sys.modules['git'] = MagicMock()
sys.modules['github'] = MagicMock()
sys.modules['github.Auth'] = MagicMock()

# Create a proper mock for redis
redis_mock = MagicMock()
Redis_mock = MagicMock()
Redis_mock.from_url = MagicMock(return_value=MagicMock())
redis_mock.Redis = Redis_mock
sys.modules['redis'] = redis_mock

from app.modules.code_provider.github.github_service import GithubService


class TestGithubServiceValidation:
    """Test cases for GithubService repository name validation."""

    class TestValidateRepoName:
        """Test cases for validate_repo_name static method."""

        def test_validate_repo_name_valid_format(self):
            """Test validation passes for valid repository names."""
            valid_names = [
                "owner/repo",
                "my-org/my-repo",
                "user_123/repo_name",
                "org-name/repo.name",
                "owner123/repo456",
                "a/b",
                "test-org/test.repo.name",
                "user_name/repo-name.v2",
            ]

            for repo_name in valid_names:
                try:
                    GithubService.validate_repo_name(repo_name)
                except ValueError:
                    pytest.fail(
                        f"validate_repo_name raised ValueError for valid name: {repo_name}"
                    )

        def test_validate_repo_name_invalid_format(self):
            """Test validation fails for invalid repository names."""
            invalid_names = [
                "repo",  # Missing owner
                "owner/",  # Missing repo name
                "/repo",  # Missing owner
                "owner//repo",  # Double slash
                "owner repo/name",  # Space in owner
                "owner/repo name",  # Space in repo
                "",  # Empty string
                "owner/repo/extra",  # Too many slashes
                "/",  # Just slash
                "//",  # Double slash only
            ]

            for repo_name in invalid_names:
                with pytest.raises(ValueError) as exc_info:
                    GithubService.validate_repo_name(repo_name)
                assert "Invalid repository name format" in str(exc_info.value) or \
                       "Repository name must be a non-empty string" in str(exc_info.value)

        def test_validate_repo_name_none(self):
            """Test validation fails for None input."""
            with pytest.raises(ValueError) as exc_info:
                GithubService.validate_repo_name(None)
            assert "Repository name must be a non-empty string" in str(exc_info.value)

        def test_validate_repo_name_not_string(self):
            """Test validation fails for non-string input."""
            invalid_inputs = [123, [], {}, True]

            for invalid_input in invalid_inputs:
                with pytest.raises(ValueError) as exc_info:
                    GithubService.validate_repo_name(invalid_input)
                assert "Repository name must be a non-empty string" in str(
                    exc_info.value
                )

        def test_validate_repo_name_empty_string(self):
            """Test validation fails for empty string."""
            with pytest.raises(ValueError) as exc_info:
                GithubService.validate_repo_name("")
            assert "Repository name must be a non-empty string" in str(exc_info.value)

        def test_validate_repo_name_whitespace_only(self):
            """Test validation fails for whitespace-only strings."""
            whitespace_names = ["   ", "\t", "\n", " / ", "  /  "]

            for repo_name in whitespace_names:
                with pytest.raises(ValueError) as exc_info:
                    GithubService.validate_repo_name(repo_name)
                assert "Invalid repository name format" in str(exc_info.value)

        def test_validate_repo_name_special_characters(self):
            """Test validation with special characters."""
            # Valid special characters (dash, underscore, dot)
            valid_special = [
                "owner-name/repo-name",
                "owner_name/repo_name",
                "owner.name/repo.name",
                "org-123/repo_v2.0",
            ]

            for repo_name in valid_special:
                try:
                    GithubService.validate_repo_name(repo_name)
                except ValueError:
                    pytest.fail(
                        f"validate_repo_name raised ValueError for valid name with special chars: {repo_name}"
                    )

            # Invalid special characters
            invalid_special = [
                "owner@name/repo",
                "owner/repo#name",
                "owner$/repo",
                "owner%/repo",
                "owner/repo*name",
            ]

            for repo_name in invalid_special:
                with pytest.raises(ValueError) as exc_info:
                    GithubService.validate_repo_name(repo_name)
                assert "Invalid repository name format" in str(exc_info.value)

        def test_validate_repo_name_leading_trailing_slashes(self):
            """Test validation fails for leading or trailing slashes."""
            invalid_slashes = [
                "/owner/repo",
                "owner/repo/",
                "/owner/repo/",
                "//owner/repo",
                "owner/repo//",
            ]

            for repo_name in invalid_slashes:
                with pytest.raises(ValueError) as exc_info:
                    GithubService.validate_repo_name(repo_name)
                assert "consecutive, leading, or trailing slashes" in str(
                    exc_info.value
                ) or "Invalid repository name format" in str(exc_info.value)

        def test_validate_repo_name_consecutive_slashes(self):
            """Test validation fails for consecutive slashes."""
            with pytest.raises(ValueError) as exc_info:
                GithubService.validate_repo_name("owner//repo")
            # This can fail at either the regex check or the consecutive slash check
            assert ("consecutive, leading, or trailing slashes" in str(exc_info.value) or
                    "Invalid repository name format" in str(exc_info.value))

        def test_validate_repo_name_case_sensitivity(self):
            """Test validation works with different cases."""
            valid_cases = [
                "Owner/Repo",
                "OWNER/REPO",
                "owner/REPO",
                "MyOrg/MyRepo",
            ]

            for repo_name in valid_cases:
                try:
                    GithubService.validate_repo_name(repo_name)
                except ValueError:
                    pytest.fail(
                        f"validate_repo_name raised ValueError for valid name: {repo_name}"
                    )

        def test_validate_repo_name_numeric(self):
            """Test validation works with numeric characters."""
            valid_numeric = [
                "owner123/repo456",
                "123owner/456repo",
                "0/0",
                "org-2024/project-v3",
            ]

            for repo_name in valid_numeric:
                try:
                    GithubService.validate_repo_name(repo_name)
                except ValueError:
                    pytest.fail(
                        f"validate_repo_name raised ValueError for valid numeric name: {repo_name}"
                    )


class TestGetBranchListValidation:
    """Test cases for get_branch_list with validation."""

    @pytest.fixture
    def mock_db(self):
        """Create a mock database session."""
        return MagicMock()

    @pytest.fixture
    def github_service(self, mock_db):
        """Create a GithubService instance with mocked dependencies."""
        with patch.object(GithubService, 'initialize_tokens'):
            with patch('app.modules.code_provider.github.github_service.Redis'):
                service = GithubService(mock_db)
                return service

    @pytest.mark.asyncio
    async def test_get_branch_list_invalid_repo_name(self, github_service):
        """Test get_branch_list raises HTTPException for invalid repo names."""
        invalid_names = ["repo", "owner/", "/repo", "owner//repo"]

        for repo_name in invalid_names:
            with pytest.raises(HTTPException) as exc_info:
                await github_service.get_branch_list(repo_name)
            assert exc_info.value.status_code == 400
            assert "Invalid repository name format" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_get_branch_list_valid_repo_name(self, github_service):
        """Test get_branch_list works with valid repo names."""
        valid_repo_name = "owner/repo"

        # Mock the get_repo method to avoid actual GitHub API calls
        mock_repo = MagicMock()
        mock_repo.default_branch = "main"
        mock_branch = MagicMock()
        mock_branch.name = "develop"
        mock_repo.get_branches.return_value = [mock_branch]

        with patch.object(github_service, 'get_repo', return_value=(MagicMock(), mock_repo)):
            result = await github_service.get_branch_list(valid_repo_name)
            assert "branches" in result
            assert "main" in result["branches"]

    @pytest.mark.asyncio
    async def test_get_branch_list_local_path_no_validation(self, github_service):
        """Test get_branch_list skips validation for local paths."""
        # Local paths shouldn't trigger validation
        # This test verifies the logic branches correctly
        local_path = "/tmp/not-a-real-path"

        # Since the path doesn't exist, it will try GitHub validation
        with pytest.raises(HTTPException) as exc_info:
            await github_service.get_branch_list(local_path)
        # Should fail on validation, not on file system check
        assert exc_info.value.status_code == 400


class TestCheckPublicRepoValidation:
    """Test cases for check_public_repo with validation."""

    @pytest.fixture
    def mock_db(self):
        """Create a mock database session."""
        return MagicMock()

    @pytest.fixture
    def github_service(self, mock_db):
        """Create a GithubService instance with mocked dependencies."""
        with patch.object(GithubService, 'initialize_tokens'):
            with patch('app.modules.code_provider.github.github_service.Redis'):
                service = GithubService(mock_db)
                return service

    @pytest.mark.asyncio
    async def test_check_public_repo_invalid_name(self, github_service):
        """Test check_public_repo raises ValueError for invalid repo names."""
        invalid_names = ["repo", "owner/", "/repo", "owner//repo", ""]

        for repo_name in invalid_names:
            with pytest.raises(ValueError) as exc_info:
                await github_service.check_public_repo(repo_name)
            assert "Invalid repository name format" in str(exc_info.value) or \
                   "Repository name must be a non-empty string" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_check_public_repo_valid_name_exists(self, github_service):
        """Test check_public_repo returns True for valid accessible repo."""
        valid_repo_name = "owner/repo"

        # Mock the GitHub instance and repo
        mock_github = MagicMock()
        mock_github.get_repo.return_value = MagicMock()

        with patch.object(
            github_service, 'get_public_github_instance', return_value=mock_github
        ):
            result = await github_service.check_public_repo(valid_repo_name)
            assert result is True

    @pytest.mark.asyncio
    async def test_check_public_repo_valid_name_not_exists(self, github_service):
        """Test check_public_repo returns False for valid but non-existent repo."""
        valid_repo_name = "owner/nonexistent"

        # Mock the GitHub instance to raise an exception
        mock_github = MagicMock()
        mock_github.get_repo.side_effect = Exception("Repository not found")

        with patch.object(
            github_service, 'get_public_github_instance', return_value=mock_github
        ):
            result = await github_service.check_public_repo(valid_repo_name)
            assert result is False
