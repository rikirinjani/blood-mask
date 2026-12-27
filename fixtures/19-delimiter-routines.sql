DELIMITER $$
CREATE PROCEDURE `synthetic_proc`(IN `p_id` int)
BEGIN
  DECLARE `msg` varchar(100) DEFAULT 'synthetic; procedure';
  IF `p_id` < 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'synthetic error';
  END IF;
  SELECT `msg`;
END$$
DELIMITER ;
DELIMITER ;;
CREATE EVENT `synthetic_event` ON SCHEDULE EVERY 1 DAY DO
  DELETE FROM `t` WHERE `created` < NOW() - INTERVAL 30 DAY;;
DELIMITER ;
