class ExperimentFailedError(RuntimeError):
    """An experiment completed execution but failed its failure policy."""