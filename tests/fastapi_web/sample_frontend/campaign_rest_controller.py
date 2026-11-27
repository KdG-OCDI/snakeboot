from snakeboot.rest import rest_controller, route


@rest_controller("/campaigns")
class CampaignRestController:
    """The API beside the frontend: what the frontend's script asks."""

    @route.get("")
    def campaigns(self) -> list[str]:
        return ["Penta"]
