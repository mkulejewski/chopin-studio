"""Run homr's CLI with one ONNX worker thread in its isolated interpreter."""

import cv2
import onnxruntime as ort

from homr.main import main


class SingleCoreInference(ort.InferenceSession):
    def __init__(self, model, sess_options=None, **kwargs):
        options = sess_options or ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        super().__init__(model, options, **kwargs)


if __name__ == "__main__":
    cv2.setNumThreads(1)
    ort.InferenceSession = SingleCoreInference
    main()
