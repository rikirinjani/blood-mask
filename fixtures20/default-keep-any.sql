USE `synthetic`;
CREATE TABLE `t` (`a` int DEFAULT 0, `b` varchar(20) DEFAULT 'pending', `d` timestamp DEFAULT CURRENT_TIMESTAMP, `e` varchar(20) DEFAULT (uuid())) ENGINE=InnoDB;
INSERT INTO `t` VALUES (1,'x','2020-01-01 00:00:00','y');
