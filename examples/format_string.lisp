(defun format-string (s out)
  (loop ((i 0) (j 0) (err 0))
    (if (or (= (char-at s i) -1) (= err 1))
        (if (= err 1) -1 (do (char-set out j 0) j))
        (do
          (if (= (char-at s i) 37)
              (do
                (setq k (+ i 1))
                (setq left 0)
                (if (= (char-at s k) 45)
                    (do
                      (setq left 1)
                      (setq k (+ k 1))))
                (setq w (scan-width s k))
                (setq k __spec_end)
                (if (= (char-at s k) 100)
                    (do
                      (setq v (read-int-line))
                      (if (= __in_err 1)
                          (recur (+ k 1) j 1)
                          (recur (+ k 1)
                                 (write-padded v out j
                                               (if (= left 1) (- 0 w) w))
                                 err)))
                    (do
                      (char-set out j (char-at s i))
                      (recur (+ i 1) (+ j 1) err))))
              (do
                (char-set out j (char-at s i))
                (recur (+ i 1) (+ j 1) err)))))))

(setq fmt (buf 33))
(setq out (buf 1024))
(setq flen (read-line-limited fmt 33))
(if (= flen -1)
    (print-str "-1")
    (do
      (setq n (format-string fmt out))
      (if (= n -1)
          (print-str "-1")
          (print-str out))))
(print-char 10)
