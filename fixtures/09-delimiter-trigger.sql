CREATE TABLE `t` (`id` int, `note` varchar(100));
DELIMITER //
CREATE TRIGGER `trg` BEFORE INSERT ON `t` FOR EACH ROW BEGIN
  IF NEW.note IS NULL THEN
    SET NEW.note = 'synthetic; default';
  END IF;
END//
DELIMITER ;
INSERT INTO `t` VALUES (1,'after trigger');
