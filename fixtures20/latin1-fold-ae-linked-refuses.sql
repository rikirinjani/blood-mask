USE `synthetic`;
CREATE TABLE `a` (`code` varchar(50) DEFAULT '', PRIMARY KEY (`code`)) ENGINE=InnoDB DEFAULT CHARSET=latin1 COLLATE=latin1_swedish_ci;
CREATE TABLE `b` (`code` varchar(50) DEFAULT '') ENGINE=InnoDB DEFAULT CHARSET=latin1 COLLATE=latin1_swedish_ci;
INSERT INTO `a` VALUES ('ä');
INSERT INTO `b` VALUES ('æ');
